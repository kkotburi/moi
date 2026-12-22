#!/usr/bin/env bash
# HTTPS 인증서 발급과 적용. 사용법: bash /srv/moi/deploy/https.sh moi.example.com
# certbot 이 Let's Encrypt 약관 동의와 이메일을 직접 물어봅니다. 다시 실행해도 됩니다.
set -euo pipefail

DOMAIN="${1:-}"
CONF=/etc/nginx/sites-available/moi

if [[ -z "$DOMAIN" ]]; then
    echo "사용법: bash /srv/moi/deploy/https.sh moi.example.com" >&2
    exit 1
fi

sudo certbot --nginx --redirect -d "$DOMAIN"

# certbot 이 새로 만든 http → https 전환 블록(80 포트)에는 로그 설정이 없어
# 위치·금액이 든 주소가 Nginx 기본 로그에 남음. moi.conf 와 같은 로그 설정을 넣음
servers() { sudo grep -cE '^[[:space:]]*server[[:space:]]*\{' "$CONF"; }
logs() { sudo grep -cE '^[[:space:]]*access_log .* moi;' "$CONF"; }
if [[ "$(logs)" -lt "$(servers)" ]]; then
    sudo sed -i -E 's#^([[:space:]]*)listen 80;#\1access_log /var/log/nginx/moi.log moi;\n\1error_log /var/log/nginx/moi_error.log crit;\n&#' "$CONF"
fi
if [[ "$(logs)" -ne "$(servers)" ]]; then
    echo "로그 설정이 빠진 server 블록이 있어요. $CONF 를 직접 확인해 주세요." >&2
    exit 1
fi

sudo nginx -t
sudo systemctl reload nginx
echo "HTTPS 적용 완료: https://$DOMAIN"
