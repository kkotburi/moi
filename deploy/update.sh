#!/usr/bin/env bash
# 서버 코드 업데이트 (백업 → pull → 반영 → 재시작). 사용법: bash /srv/moi/deploy/update.sh
# 화면은 내 PC 에서 deploy/upload-frontend.ps1 로 따로 올립니다.
set -euo pipefail

main() {
    cd /srv/moi
    bash deploy/backup.sh
    git pull --ff-only

    backend/venv/bin/pip install -r backend/requirements.txt
    ai-proxy/venv/bin/pip install -r ai-proxy/requirements.txt

    cd backend
    venv/bin/python manage.py migrate --noinput
    venv/bin/python manage.py collectstatic --noinput

    sudo cp /srv/moi/deploy/systemd/moi-*.service /etc/systemd/system/
    sudo systemctl daemon-reload
    sudo systemctl restart moi-backend moi-ai
    bash /srv/moi/deploy/check.sh
    echo "업데이트 완료"
}

# pull 로 이 파일이 바뀌어도 안전하도록 전체를 읽은 뒤 실행
main; exit
