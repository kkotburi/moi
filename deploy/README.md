# AWS 배포 (EC2 한 대)

Nginx가 화면(`dist/`)과 사진을 직접 내보내고, `/api`와 `/admin`은 Django(:8000)로 넘깁니다. ai-proxy(:8001)는 서버 안에서만 부릅니다.

아래 `moi.example.com`, `<서버 IP>`, `<키.pem 경로>`는 실제 값으로 바꿉니다.

## 1. AWS 준비

- EC2: 서울 리전, Ubuntu 24.04, t3.small, gp3 20GB
- 보안 그룹: 22번은 내 IP만, 80·443은 전체 허용 (8000·8001은 열지 않음)
- 탄력적 IP를 연결하고 도메인의 A 레코드로 지정 (현재 위치 기능과 관리자 로그인에 HTTPS가 필요)

## 2. 첫 설치 (서버)

```bash
sudo mkdir -p /srv/moi && sudo chown ubuntu:ubuntu /srv/moi
git clone -b develop https://github.com/kkotburi/moi.git /srv/moi
bash /srv/moi/deploy/setup.sh moi.example.com
```

`setup.sh`는 `backend/.env`를 배포용 값(시크릿 키 자동 생성, `DEBUG=False`)으로 만듭니다.

## 3. 키 입력과 데이터 받기 (서버)

`nano`로 `/srv/moi/ai-proxy/.env`에 `AI_API_KEY`를, `/srv/moi/backend/.env`에 공공데이터 키를 넣은 뒤 실행합니다.

```bash
sudo systemctl restart moi-backend moi-ai
cd /srv/moi/backend
venv/bin/python manage.py collect_data
venv/bin/python manage.py createsuperuser
venv/bin/python manage.py check --deploy
```

공개 서버에는 `load_sample`과 커뮤니티 샘플을 넣지 않습니다.

## 4. 화면 올리기 (내 PC, 저장소 폴더)

```powershell
powershell -ExecutionPolicy Bypass -File deploy\upload-frontend.ps1 -Server <서버 IP> -Key <키.pem 경로>
```

지도를 쓰려면 먼저 `frontend/.env`에 `VITE_KAKAO_MAP_KEY`를 넣고, 카카오 개발자 콘솔에 `https://moi.example.com`을 등록합니다.

## 5. HTTPS (서버)

```bash
bash /srv/moi/deploy/https.sh moi.example.com
```

`certbot`을 직접 실행하지 않습니다. certbot이 추가하는 `http` → `https` 전환 블록에는 로그 설정이 없어서, 스크립트가 위치·금액이 남지 않는 로그 설정을 함께 넣습니다.

접속해서 회원가입, 사진 업로드, 현재 위치, AI 추천을 확인합니다.

## 운영 (서버)

| 할 일 | 명령 |
|---|---|
| 코드 업데이트 (백업 포함) | `bash /srv/moi/deploy/update.sh` |
| 백업 (`~/moi-backups`, 자동 삭제 없음) | `bash /srv/moi/deploy/backup.sh` |
| 상태 확인 | `bash /srv/moi/deploy/check.sh` |
| 로그 | `journalctl -u moi-backend -n 50`, `journalctl -u moi-ai -n 50` |

- 백업은 같은 서버에 저장되므로 가끔 내 PC나 S3로 옮겨 둡니다.
- `nginx/moi.conf`를 고쳐도 서버에는 자동 반영되지 않습니다(certbot이 서버 파일에 HTTPS 설정을 추가하기 때문). `/etc/nginx/sites-available/moi`를 직접 고치고 `sudo nginx -t && sudo systemctl reload nginx`를 실행합니다.
