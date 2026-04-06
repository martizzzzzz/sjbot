# 승주봇 셋업 가이드

## 파일 구조

```
bot.py            ← 메인 봇 서버
system_prompt.py  ← Claude 시스템 프롬프트 (수정 가능)
requirements.txt  ← Python 패키지
.env.example      ← 환경 변수 예시 → .env로 복사해서 값 채우기
```

---

## Step 1. Slack App 생성

1. https://api.slack.com/apps → **Create New App** → From scratch
2. App 이름: `승주봇` / 워크스페이스: Musinsa
3. **OAuth & Permissions** → Bot Token Scopes 추가:
   - `channels:history` — 채널 메시지 읽기
   - `channels:read` — 채널 정보
   - `chat:write` — 메시지 전송
   - `files:read` — 첨부 이미지 읽기
   - `users:read` — 유저 정보
4. **Install to Workspace** → Bot Token (`xoxb-...`) 복사
5. **Basic Information** → Signing Secret 복사

---

## Step 2. Event Subscriptions 설정

1. Slack App → **Event Subscriptions** → Enable Events: ON
2. Request URL: `https://your-server.com/slack/events`
   - 서버 배포 후 입력 (ngrok 로컬 테스트 가능)
3. **Subscribe to bot events** 추가:
   - `message.channels` — 채널 메시지

---

## Step 3. 환경 변수 설정

```bash
cp .env.example .env
# .env 파일 열어서 각 값 채우기
```

### JIRA API Token 발급
- https://id.atlassian.com/manage-profile/security/api-tokens
- **Create API token** → 복사

### Figma Personal Access Token (선택)
- Figma → Account Settings → Personal access tokens → Generate

---

## Step 4. 로컬 실행 및 테스트

```bash
# 패키지 설치
pip install -r requirements.txt

# 환경 변수 로드 후 실행
python -m dotenv run python bot.py

# 별도 터미널에서 ngrok으로 외부 노출
ngrok http 3000
# → ngrok URL을 Slack Event Subscriptions Request URL에 입력
```

---

## Step 5. 배포 (Railway 권장)

```bash
# Railway CLI 설치
npm install -g @railway/cli

# 배포
railway login
railway init
railway up

# 환경 변수는 Railway 대시보드에서 설정
# 배포 후 생성된 URL을 Slack Request URL로 업데이트
```

또는 **Dockerfile** 사용:
```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .
CMD ["gunicorn", "bot:flask_app", "--bind", "0.0.0.0:3000"]
```

---

## 봇 동작 흐름

```
#pxd_디디 채널에 메시지 수신
↓
Marti(@U05A6T2M60J)가 태그되어 있는가?
→ NO: 무시
→ YES: 계속

디자인 관련 메시지인가? (피그마 링크 / 이미지 / 키워드)
→ NO: 무시
→ YES: 계속

JIRA 또는 Confluence 링크가 있는가?
→ NO: "링크 공유해주세요" 요청 후 종료
→ YES: 계속

JIRA/Confluence/Figma 내용 수집
↓
Claude API (claude-opus-4-6) 로 피드백 생성
↓
스레드에 피드백 답글 전송
```

---

## 시스템 프롬프트 수정 방법

`system_prompt.py`의 `SYSTEM_PROMPT` 변수를 직접 수정하면 됩니다.
서버 재시작 없이 반영하려면 파일을 동적으로 로드하도록 변경 가능.

---

## 트리거 조건 변경 방법

`bot.py`의 아래 변수를 수정:
```python
MARTI_USER_ID = "U05A6T2M60J"      # Marti Slack ID
TARGET_CHANNEL_ID = "C0432539KK8"  # #pxd_디디 채널 ID
```

DM 등 다른 채널에서도 활성화하려면 `on_mention` 함수 주석 해제.
