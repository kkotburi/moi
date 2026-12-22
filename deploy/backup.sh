#!/usr/bin/env bash
# DB 와 올린 사진을 ~/moi-backups 에 저장. 사용법: bash /srv/moi/deploy/backup.sh
# 오래된 백업은 자동으로 지우지 않습니다.
set -euo pipefail

umask 077  # 회원 정보가 들어 있으므로 ubuntu 만 읽음
OUT="$HOME/moi-backups/$(date +%Y%m%d-%H%M%S)"
mkdir -p "$OUT"
cd /srv/moi/backend
# 서버가 켜져 있어도 안전하게 복사 (cp 는 쓰는 중이면 깨질 수 있음)
sqlite3 db.sqlite3 ".timeout 20000" ".backup '$OUT/db.sqlite3'"
if [[ -d media ]]; then
    tar -czf "$OUT/media.tar.gz" media
fi
echo "백업 저장: $OUT"
