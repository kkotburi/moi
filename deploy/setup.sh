#!/usr/bin/env bash
# 서버 첫 설치 (Ubuntu, ubuntu 계정). 사용법: bash /srv/moi/deploy/setup.sh moi.example.com
# 이미 있는 .env 와 Nginx 설정은 덮어쓰지 않으므로 실패하면 다시 실행해도 됩니다.
set -euo pipefail

APP=/srv/moi
DOMAIN="${1:-}"

if [[ ! "$DOMAIN" =~ ^[A-Za-z0-9.-]+\.[A-Za-z]{2,}$ ]]; then
    echo "사용법: bash $APP/deploy/setup.sh moi.example.com" >&2
    exit 1
fi
if [[ "$(id -un)" != ubuntu ]]; then
    echo "ubuntu 계정으로 실행해 주세요 (sudo 없이)." >&2
    exit 1
fi
if [[ ! -f "$APP/backend/manage.py" ]]; then
    echo "$APP 에 저장소를 먼저 clone 해 주세요." >&2
    exit 1
fi

echo "== 패키지 설치"
sudo apt-get update
sudo apt-get install -y python3-venv nginx certbot python3-certbot-nginx sqlite3 curl

echo "== 파이썬 패키지"
for part in backend ai-proxy; do
    python3 -m venv "$APP/$part/venv"
    "$APP/$part/venv/bin/pip" install -r "$APP/$part/requirements.txt"
done
"$APP/backend/venv/bin/pip" install gunicorn

echo "== .env"
umask 077  # .env 는 ubuntu 만 읽음
if [[ ! -f "$APP/backend/.env" ]]; then
    SECRET="$(python3 -c 'import secrets; print(secrets.token_urlsafe(50))')"
    sed -e "s|^DJANGO_SECRET_KEY=.*|DJANGO_SECRET_KEY=$SECRET|" \
        -e "s|^DJANGO_DEBUG=.*|DJANGO_DEBUG=False|" \
        -e "s|^DJANGO_ALLOWED_HOSTS=.*|DJANGO_ALLOWED_HOSTS=$DOMAIN|" \
        -e "s|^# *DJANGO_BEHIND_PROXY=.*|DJANGO_BEHIND_PROXY=True|" \
        -e "s|^# *DJANGO_NUM_PROXIES=.*|DJANGO_NUM_PROXIES=1|" \
        "$APP/backend/.env.example" > "$APP/backend/.env.new"
    mv "$APP/backend/.env.new" "$APP/backend/.env"
fi
if [[ ! -f "$APP/ai-proxy/.env" ]]; then
    cp "$APP/ai-proxy/.env.example" "$APP/ai-proxy/.env"
fi
umask 022  # 정적 파일은 Nginx 도 읽어야 함

echo "== DB 와 정적 파일"
cd "$APP/backend"
venv/bin/python manage.py migrate --noinput
venv/bin/python manage.py loaddata categories survey good_price_shops
venv/bin/python manage.py collectstatic --noinput
mkdir -p media "$APP/frontend/dist"

echo "== 서비스"
sudo cp "$APP"/deploy/systemd/moi-*.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable moi-backend moi-ai
sudo systemctl restart moi-backend moi-ai

echo "== Nginx"
if [[ ! -f /etc/nginx/sites-available/moi ]]; then
    sed "s/__DOMAIN__/$DOMAIN/g" "$APP/deploy/nginx/moi.conf" | sudo tee /etc/nginx/sites-available/moi > /dev/null
fi
sudo ln -sfn /etc/nginx/sites-available/moi /etc/nginx/sites-enabled/moi
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t
sudo systemctl reload nginx

bash "$APP/deploy/check.sh"
echo "첫 설치 완료. 남은 일은 deploy/README.md 의 3번부터 보세요."
