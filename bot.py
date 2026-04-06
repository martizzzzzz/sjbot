"""
승주봇 - Marti 디자인 피드백 자동 응답 봇
Slack Bolt (Python) + Claude API + JIRA/Confluence + Figma
"""

import os
import re
import logging
from slack_bolt import App
from slack_bolt.adapter.flask import SlackRequestHandler
from flask import Flask, request
import anthropic
import requests
from system_prompt import SYSTEM_PROMPT

# ── 로깅 설정 ──────────────────────────────────────────────
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ── 환경 변수 ──────────────────────────────────────────────
SLACK_BOT_TOKEN   = os.environ["SLACK_BOT_TOKEN"]        # xoxb-...
SLACK_SIGNING_SECRET = os.environ["SLACK_SIGNING_SECRET"]
ANTHROPIC_API_KEY = os.environ["ANTHROPIC_API_KEY"]
JIRA_BASE_URL     = os.environ.get("JIRA_BASE_URL", "https://jira.team.musinsa.com")
JIRA_EMAIL        = os.environ["JIRA_EMAIL"]
JIRA_API_TOKEN    = os.environ["JIRA_API_TOKEN"]
CONFLUENCE_BASE_URL = os.environ.get("CONFLUENCE_BASE_URL", "https://wiki.team.musinsa.com")
FIGMA_TOKEN       = os.environ.get("FIGMA_TOKEN", "")

# Marti의 Slack User ID
# 슬랙에서 @오승주(Marti)/MSSnP Product Design/MSSnP Discovery Design 멘션 시 사용되는 ID
MARTI_USER_ID = "U05A6T2M60J"

# 피드백 대상 채널 ID (#pxd_디디)
TARGET_CHANNEL_ID = "C0432539KK8"

# ── 클라이언트 초기화 ────────────────────────────────────────
app = App(token=SLACK_BOT_TOKEN, signing_secret=SLACK_SIGNING_SECRET)
claude = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
flask_app = Flask(__name__)
handler = SlackRequestHandler(app)


# ════════════════════════════════════════════════════════════
# 유틸리티 함수
# ════════════════════════════════════════════════════════════

def is_design_review_message(text: str, files: list) -> bool:
    """디자인 시안 공유/피드백 요청 메시지인지 판단"""
    design_keywords = [
        "figma", "피그마", "시안", "확인", "피드백", "리뷰",
        "A안", "B안", "C안", "수정", "공유드립니다", "부탁드립니다",
    ]
    text_lower = (text or "").lower()
    has_keyword = any(kw.lower() in text_lower for kw in design_keywords)
    has_figma_link = "figma.com" in text_lower
    has_image = any(
        f.get("mimetype", "").startswith("image/") for f in (files or [])
    )
    return has_keyword or has_figma_link or has_image


def extract_links(text: str) -> dict:
    """메시지에서 각종 링크를 추출"""
    return {
        "figma": re.findall(r"https://www\.figma\.com/[^\s>]+", text or ""),
        "jira":  re.findall(r"https://jira\.team\.musinsa\.com/browse/[^\s>]+", text or ""),
        "wiki":  re.findall(r"https://wiki\.team\.musinsa\.com/[^\s>]+", text or ""),
    }


def has_prd_context(links: dict) -> bool:
    """JIRA 또는 Confluence 링크가 있는지 확인"""
    return bool(links.get("jira") or links.get("wiki"))


# ════════════════════════════════════════════════════════════
# 외부 데이터 패칭
# ════════════════════════════════════════════════════════════

def fetch_jira_issue(url: str) -> str:
    """JIRA 티켓 내용 가져오기"""
    try:
        issue_key = url.rstrip("/").split("/browse/")[-1].split("?")[0]
        api_url = f"{JIRA_BASE_URL}/rest/api/2/issue/{issue_key}"
        res = requests.get(
            api_url,
            auth=(JIRA_EMAIL, JIRA_API_TOKEN),
            timeout=10,
        )
        if res.status_code != 200:
            return f"[JIRA 티켓 조회 실패: {res.status_code}]"

        data = res.json()
        fields = data.get("fields", {})
        summary     = fields.get("summary", "")
        description = fields.get("description", "") or ""
        status      = fields.get("status", {}).get("name", "")
        # 너무 길면 앞 2000자만
        description = description[:2000] if len(description) > 2000 else description

        return (
            f"[JIRA] {issue_key}: {summary}\n"
            f"상태: {status}\n"
            f"설명:\n{description}"
        )
    except Exception as e:
        logger.error(f"JIRA fetch error: {e}")
        return "[JIRA 티켓을 불러오지 못했습니다]"


def fetch_confluence_page(url: str) -> str:
    """Confluence 페이지 내용 가져오기"""
    try:
        # /wiki/spaces/SPACE/pages/PAGE_ID 형태에서 page ID 추출
        match = re.search(r"/pages/(\d+)", url)
        if not match:
            return "[Confluence URL에서 페이지 ID를 찾을 수 없습니다]"

        page_id = match.group(1)
        api_url = f"{CONFLUENCE_BASE_URL}/rest/api/content/{page_id}?expand=body.storage"
        res = requests.get(
            api_url,
            auth=(JIRA_EMAIL, JIRA_API_TOKEN),  # 동일 계정 사용
            timeout=10,
        )
        if res.status_code != 200:
            return f"[Confluence 페이지 조회 실패: {res.status_code}]"

        data = res.json()
        title   = data.get("title", "")
        body_html = data.get("body", {}).get("storage", {}).get("value", "")
        # HTML 태그 제거 (간단 처리)
        body_text = re.sub(r"<[^>]+>", " ", body_html)
        body_text = re.sub(r"\s+", " ", body_text).strip()
        body_text = body_text[:2000] if len(body_text) > 2000 else body_text

        return f"[Confluence] {title}\n{body_text}"
    except Exception as e:
        logger.error(f"Confluence fetch error: {e}")
        return "[Confluence 페이지를 불러오지 못했습니다]"


def fetch_figma_context(url: str) -> str:
    """Figma 파일 메타 정보 가져오기 (선택적)"""
    if not FIGMA_TOKEN:
        return ""
    try:
        # URL에서 file key 및 node-id 추출
        match = re.search(r"figma\.com/design/([^/\?]+)", url)
        if not match:
            return ""
        file_key = match.group(1)
        node_match = re.search(r"node-id=([^&\s>]+)", url)
        node_id = node_match.group(1).replace("-", ":") if node_match else None

        api_url = f"https://api.figma.com/v1/files/{file_key}"
        if node_id:
            api_url += f"/nodes?ids={node_id}"

        res = requests.get(
            api_url,
            headers={"X-Figma-Token": FIGMA_TOKEN},
            timeout=10,
        )
        if res.status_code != 200:
            return ""

        data = res.json()
        name = data.get("name", "")
        return f"[Figma 파일명: {name}]"
    except Exception as e:
        logger.error(f"Figma fetch error: {e}")
        return ""


# ════════════════════════════════════════════════════════════
# Claude 피드백 생성
# ════════════════════════════════════════════════════════════

def build_user_message(event_text: str, context_parts: list, files: list) -> list:
    """
    Claude에게 보낼 user 메시지 구성.
    이미지가 있으면 vision 형식으로 포함.
    """
    content = []

    # 텍스트 컨텍스트
    context_str = "\n\n".join(context_parts) if context_parts else ""
    message_text = (
        f"[팀원 메시지]\n{event_text}\n\n"
        f"{('[수집된 배경 정보]\n' + context_str) if context_str else ''}"
    )
    content.append({"type": "text", "text": message_text})

    # 이미지 첨부 (Slack 파일)
    for f in (files or []):
        if f.get("mimetype", "").startswith("image/") and f.get("url_private"):
            try:
                img_res = requests.get(
                    f["url_private"],
                    headers={"Authorization": f"Bearer {SLACK_BOT_TOKEN}"},
                    timeout=10,
                )
                if img_res.status_code == 200:
                    import base64
                    img_b64 = base64.b64encode(img_res.content).decode()
                    content.append({
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": f["mimetype"],
                            "data": img_b64,
                        },
                    })
            except Exception as e:
                logger.error(f"Image fetch error: {e}")

    return content


def generate_feedback(event_text: str, context_parts: list, files: list) -> str:
    """Claude API로 피드백 생성"""
    try:
        user_content = build_user_message(event_text, context_parts, files)
        response = claude.messages.create(
            model="claude-opus-4-6",
            max_tokens=2048,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_content}],
        )
        return response.content[0].text
    except Exception as e:
        logger.error(f"Claude API error: {e}")
        return "피드백 생성 중 오류가 발생했습니다. 잠시 후 다시 시도해주세요."


# ════════════════════════════════════════════════════════════
# Slack 이벤트 핸들러
# ════════════════════════════════════════════════════════════

def handle_design_message(event: dict, say, client):
    """디자인 시안 공유 메시지 처리 핵심 로직"""
    text     = event.get("text", "")
    files    = event.get("files", [])
    ts       = event.get("ts")
    thread_ts = event.get("thread_ts", ts)
    channel  = event.get("channel")
    user     = event.get("user")

    # 봇 자신의 메시지 or Marti 본인 메시지 무시
    if user in (MARTI_USER_ID,) or event.get("bot_id"):
        return

    # 디자인 관련 메시지인지 확인
    if not is_design_review_message(text, files):
        return

    links = extract_links(text)

    # PRD 맥락 없으면 먼저 요청
    if not has_prd_context(links):
        say(
            text=(
                "안녕하세요! 승주봇이 Marti님 대신 피드백 전달해드릴게요 :robot_face:\n\n"
                "피드백 전에 관련 *JIRA 티켓* 또는 *Wiki(Confluence) 문서* 링크를 "
                "함께 공유해주실 수 있을까요?\n"
                "기능 배경을 파악한 후 더 정확한 피드백을 드릴 수 있을 것 같아요! :pray:"
            ),
            thread_ts=thread_ts,
            channel=channel,
        )
        return

    # 배경 정보 수집
    context_parts = []

    for jira_url in links["jira"]:
        context_parts.append(fetch_jira_issue(jira_url))

    for wiki_url in links["wiki"]:
        context_parts.append(fetch_confluence_page(wiki_url))

    for figma_url in links["figma"]:
        figma_ctx = fetch_figma_context(figma_url)
        if figma_ctx:
            context_parts.append(figma_ctx)

    # 피드백 생성 중 알림
    loading_res = client.chat_postMessage(
        channel=channel,
        thread_ts=thread_ts,
        text=":hourglass_flowing_sand: 시안 분석 중입니다. 잠시만 기다려주세요...",
    )

    # Claude로 피드백 생성
    feedback = generate_feedback(text, context_parts, files)

    # 로딩 메시지 업데이트 → 실제 피드백으로 교체
    client.chat_update(
        channel=channel,
        ts=loading_res["ts"],
        text=feedback,
    )


# ── 채널 메시지 이벤트 ───────────────────────────────────────
@app.event("message")
def on_message(event, say, client):
    """
    #pxd_디디 채널에서 Marti(@U05A6T2M60J)가 태그된 메시지에만 반응.
    - 대상 채널: TARGET_CHANNEL_ID (#pxd_디디)
    - 조건: 메시지 본문에 Marti User ID가 멘션되어 있을 것
    """
    # 1) 대상 채널만 처리
    if event.get("channel") != TARGET_CHANNEL_ID:
        return

    # 2) 봇 자신의 메시지 무시
    if event.get("bot_id"):
        return

    # 3) Marti가 직접 쓴 메시지 무시
    if event.get("user") == MARTI_USER_ID:
        return

    # 4) 파일 공유 서브타입은 허용, 나머지 서브타입 무시
    subtype = event.get("subtype")
    if subtype and subtype not in ("file_share",):
        return

    # 5) 핵심 조건: 메시지에 Marti가 멘션되어 있어야 함
    text = event.get("text", "")
    if MARTI_USER_ID not in text:
        return

    handle_design_message(event, say, client)


# ── app_mention은 DM/타채널용으로 비활성화 (필요 시 주석 해제) ───
# @app.event("app_mention")
# def on_mention(event, say, client):
#     handle_design_message(event, say, client)


# ════════════════════════════════════════════════════════════
# Flask 라우팅
# ════════════════════════════════════════════════════════════

@flask_app.route("/slack/events", methods=["POST"])
def slack_events():
    return handler.handle(request)


@flask_app.route("/health", methods=["GET"])
def health():
    return {"status": "ok"}, 200


# ════════════════════════════════════════════════════════════
# 실행
# ════════════════════════════════════════════════════════════

if __name__ == "__main__":
    flask_app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 3000)))
