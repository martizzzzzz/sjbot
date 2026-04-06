#!/bin/bash
# ──────────────────────────────────────────────
# 승주봇 서버 시작 스크립트
# ──────────────────────────────────────────────

set -e

echo "🤖 승주봇 시작 중..."

# .env 파일 존재 확인
if [ ! -f ".env" ]; then
    echo "❌ .env 파일이 없습니다."
    echo "   cp .env.example .env 실행 후 값을 채워주세요."
    exit 1
fi

# 가상환경 활성화 (있는 경우)
if [ -d "venv" ]; then
    echo "✅ 가상환경 활성화"
    source venv/bin/activate
fi

# 의존성 설치 (처음 실행 시)
echo "📦 패키지 확인 중..."
pip install -r requirements.txt -q

# 서버 실행
echo "🚀 승주봇 서버 실행 (포트: ${PORT:-3000})"
python bot.py
