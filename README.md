# 승주봇 (SeungjuBot)

Marti(@오승주)의 디자인 피드백을 자동으로 전달해주는 슬랙봇.
`#pxd_디디` 채널에서 Marti가 태그되면 Claude AI가 시안을 분석하고 피드백을 전달합니다.

---

## 동작 방식

```
팀원이 #pxd_디디에 시안 + @오승주 멘션
        ↓
승주봇이 JIRA/Wiki 링크 확인
        ↓ (없으면 먼저 요청)
JIRA 티켓 + Confluence PRD + 이미지 분석
        ↓
Claude API로 피드백 생성
        ↓
스레드에 "승주봇이 Marti님 대신 피드백 전달해드릴게요 🤖" 로 답글
```

---

## 기술 스택

- **Python 3.11+** + Slack Bolt + Flask
- **Claude API** (claude-opus-4-6) — 피드백 생성
- **JIRA REST API** — 티켓 배경 파악
- **Confluence REST API** — PRD 파악
- **Figma API** — 파일 메타 파악

---

## 로컬 설치 및 실행

### 1. 저장소 클론

```bash
git clone https://github.com/<your-username>/seungju-bot.git
cd seungju-bot
```

### 2. 가상환경 세팅

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 3. 환경 변수 설정

```bash
cp .env.example .env
# .env 파일 열어서 각 값 채우기
```

| 변수 | 설명 |
|------|------|
| `SLACK_BOT_TOKEN` | Slack App > OAuth & Permissions > Bot Token (`xoxb-...`) |
| `SLACK_SIGNING_SECRET` | Slack App > Basic Information > Signing Secret |
| `ANTHROPIC_API_KEY` | [console.anthropic.com](https://console.anthropic.com) |
| `JIRA_EMAIL` | Musinsa JIRA 로그인 이메일 |
| `JIRA_API_TOKEN` | JIRA > 프로필 > Personal Access Token |
| `FIGMA_TOKEN` | Figma > Account Settings > Personal Access Tokens (선택) |

### 4. 서버 실행

```bash
bash start.sh
# 또는
python bot.py
```

---

## 원격 서버 배포 (무신사 내부 서버 방식)

> 무신사 내부에 이미 ngrok이 상시 구동 중인 원격 서버가 있습니다.
> 해당 서버에 이 저장소를 클론해서 실행하면 Slack App 신규 승인 없이 배포 가능합니다.

### 1. GitHub에 배포용 태그 생성

```
GitHub 저장소 → Releases → Create a new release
→ Choose a tag: v1.0.0 (새 태그 입력)
→ Target: main
→ Release title: 승주봇 v1.0.0 배포
→ Publish release
```

### 2. 원격 서버 접속

macOS `화면 공유` 앱 실행 (`Cmd + Space` → "화면 공유") 후 원격 접속 주소 입력.
(접속 정보는 내부 위키 [슬랙봇 배포하기](https://wiki.team.musinsa.com/wiki/spaces/SVCDEV/pages/348260703) 참고)

### 3. 기존 봇 프로세스 확인 후 승주봇 실행

> ⚠️ 원격 서버에서 **ngrok은 절대 종료하지 마세요.** URL이 바뀌면 슬랙봇 전체가 끊깁니다.

```bash
# 승주봇 저장소 클론 (처음만)
git clone https://github.com/<your-username>/seungju-bot.git
cd seungju-bot

# .env 설정 (처음만)
cp .env.example .env
nano .env  # 값 입력

# 실행
bash start.sh
```

### 4. 새 버전 배포 시

```bash
git fetch --tags
git checkout tags/v1.1.0
bash start.sh
```

---

## Slack App 설정 (최초 1회)

1. [api.slack.com/apps](https://api.slack.com/apps) → Create New App → From scratch
2. **Bot Token Scopes** 추가:
   - `channels:history` `channels:read` `chat:write` `files:read`
   - `app_mentions:read` `users:read` `team:read`
3. **Event Subscriptions** 활성화:
   - Request URL: `https://<ngrok-url>/slack/events`
   - Subscribe to bot events: `message.channels`
4. Install to Workspace
5. `#pxd_디디` 채널에 봇 초대: `/invite @승주봇`

---

## 파일 구조

```
seungju-bot/
├── bot.py            # 메인 서버 (Flask + Slack Bolt)
├── system_prompt.py  # Claude 시스템 프롬프트 (피드백 기준/MDS 2.0)
├── requirements.txt  # Python 패키지
├── start.sh          # 서버 시작 스크립트
├── .env.example      # 환경 변수 템플릿
├── .gitignore        # .env 등 민감 파일 제외
└── README.md
```
