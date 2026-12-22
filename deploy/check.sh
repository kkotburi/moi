#!/usr/bin/env bash
# 두 서버가 응답하는지 확인. 사용법: bash /srv/moi/deploy/check.sh
set -euo pipefail

HOST="$(sed -n 's/^DJANGO_ALLOWED_HOSTS=\([^,]*\).*/\1/p' /srv/moi/backend/.env)"
get() { curl -fsS --retry 10 --retry-delay 1 --retry-connrefused --max-time 10 "$@"; }

get http://127.0.0.1:8001/health
echo
get -o /dev/null -H "Host: $HOST" -H 'X-Forwarded-Proto: https' http://127.0.0.1:8000/api/v1/categories/
echo "백엔드 정상"
