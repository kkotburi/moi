"""모이(moi) Django 설정.

비밀 값은 backend/.env 에 두고 코드에는 넣지 않습니다. (.env.example 참고)
"""
import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / '.env')

def env_list(name, default=''):
    return [v.strip() for v in os.getenv(name, default).split(',') if v.strip()]


# 기본값은 '배포 모드'(DEBUG 꺼짐). 개발할 때는 .env 에 DJANGO_DEBUG=True (.env.example 그대로 복사하면 됨)
DEBUG = os.getenv('DJANGO_DEBUG', 'False') == 'True'
SECRET_KEY = os.getenv('DJANGO_SECRET_KEY', '')
if not SECRET_KEY or SECRET_KEY == 'change-me':
    if not DEBUG:
        raise ImproperlyConfigured('배포 모드에서는 .env 에 DJANGO_SECRET_KEY 를 꼭 넣어 주세요. (README 배포 절 참고)')
    SECRET_KEY = 'django-insecure-dev-only'
ALLOWED_HOSTS = env_list('DJANGO_ALLOWED_HOSTS', '127.0.0.1,localhost')

INSTALLED_APPS = [
    # 우리 앱
    'accounts',
    'surveys',
    'ledger',
    'challenges',
    'prices',
    'stats',
    'coach',
    # 외부 패키지
    'corsheaders',
    'rest_framework',
    'rest_framework.authtoken',
    'dj_rest_auth',
    'django.contrib.sites',
    'allauth',
    'allauth.account',
    'allauth.socialaccount',  # dj-rest-auth 회원가입 코드가 import 하므로 필요 (소셜 로그인은 쓰지 않음)
    'dj_rest_auth.registration',
    # Django 기본
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'corsheaders.middleware.CorsMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'allauth.account.middleware.AccountMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'

# DB는 아직 정하지 않아 개발용 SQLite만 둡니다.
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
        # 트랜잭션 시작 때 바로 쓰기 잠금을 잡아 동시 요청을 한 줄로 세움 (챌린지 정원 초과 방지)
        'OPTIONS': {'transaction_mode': 'IMMEDIATE', 'timeout': 20},
    }
}

AUTH_USER_MODEL = 'accounts.User'

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LANGUAGE_CODE = 'ko-kr'
TIME_ZONE = 'Asia/Seoul'
USE_I18N = True
USE_TZ = True

STATIC_URL = 'static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
# 올린 파일(프로필 사진). 개발 서버(DEBUG)에서만 Django가 내줌 — 배포할 때는 웹 서버가 MEDIA_ROOT 를 /media/ 로 내줘야 함
MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

# ---- 배포
# 화면(Vue 빌드)을 API와 다른 주소에서 띄울 때 그 주소를 허용 (예: https://moi.example.com)
CORS_ALLOWED_ORIGINS = env_list('CORS_ALLOWED_ORIGINS')
CSRF_TRUSTED_ORIGINS = env_list('CSRF_TRUSTED_ORIGINS')  # 관리자 화면을 https 주소로 쓸 때
if not DEBUG:
    SESSION_COOKIE_SECURE = os.getenv('DJANGO_SECURE_COOKIES', 'True') == 'True'
    CSRF_COOKIE_SECURE = SESSION_COOKIE_SECURE
    SECURE_SSL_REDIRECT = os.getenv('DJANGO_SSL_REDIRECT', 'False') == 'True'  # https 를 앞단(Nginx 등)이 처리하면 False
    SECURE_HSTS_SECONDS = int(os.getenv('DJANGO_HSTS_SECONDS', '0'))
    if os.getenv('DJANGO_BEHIND_PROXY', 'False') == 'True':
        SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# ---------------------------------------------------------------- DRF
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'accounts.tokens.IdleTokenAuthentication',
    ],
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticatedOrReadOnly',
    ],
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 20,
    # 앞단 프록시 수. 0이면 X-Forwarded-For 를 믿지 않음 (Nginx 뒤에 두면 1)
    'NUM_PROXIES': int(os.getenv('DJANGO_NUM_PROXIES', '0')),
    # AI를 부르는 API는 사용자당 호출 수를 제한합니다.
    'DEFAULT_THROTTLE_RATES': {
        'ai': os.getenv('AI_THROTTLE_RATE', '30/day'),
        'ai_relevance': os.getenv('AI_RELEVANCE_THROTTLE_RATE', '50/day'),  # 모임 글 쓰기·수정
        'coach': os.getenv('COACH_THROTTLE_RATE', '30/day'),  # AI 챌린지 추천
        'login': os.getenv('LOGIN_THROTTLE_RATE', '5/min'),  # 같은 IP + 같은 아이디
        'login_ip': os.getenv('LOGIN_IP_THROTTLE_RATE', '60/hour'),  # 같은 IP
        'availability': os.getenv('AVAILABILITY_THROTTLE_RATE', '60/hour'),  # 가입 화면 중복 확인 (같은 IP)
        'nearby': os.getenv('NEARBY_THROTTLE_RATE', '60/min'),  # 주변 절약 판매처 추천 (같은 IP)
        'password_check': os.getenv('PASSWORD_CHECK_THROTTLE_RATE', '5/min'),  # 탈퇴 전 비밀번호 확인 (사용자별)
    },
}

# ---------------------------------------------------------------- 로그
# 개발 서버 접속 로그에서 위치·내가 낸 금액을 가림. 배포할 때는 웹 서버(Nginx 등)의 접속 로그에서도 가려야 함 (README 배포 절)
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'filters': {'mask_private': {'()': 'common.logs.MaskPrivateParams'}},
    'formatters': {'server': {'()': 'django.utils.log.ServerFormatter', 'format': '[{server_time}] {message}', 'style': '{'}},
    'handlers': {'server': {'class': 'logging.StreamHandler', 'formatter': 'server', 'filters': ['mask_private']}},
    'loggers': {'django.server': {'handlers': ['server'], 'level': 'INFO', 'propagate': False}},
}

# ---------------------------------------------------------------- 회원 (dj-rest-auth + allauth)
SITE_ID = 1
REST_AUTH = {
    'REGISTER_SERIALIZER': 'accounts.serializers.CustomRegisterSerializer',
    'USER_DETAILS_SERIALIZER': 'accounts.serializers.UserDetailsSerializer',
    'PASSWORD_CHANGE_SERIALIZER': 'accounts.serializers.PasswordChangeSerializer',
    'OLD_PASSWORD_FIELD_ENABLED': True,  # 비밀번호를 바꿀 때 현재 비밀번호를 서버에서도 확인 (기본값은 확인하지 않음)
    'SESSION_LOGIN': False,
    'TOKEN_CREATOR': 'accounts.tokens.create_token',
}
# 마지막으로 쓴 때부터 이만큼 지나면 로그인 토큰 만료. 화면은 30분에 로그아웃하고(frontend/src/utils/session.js),
# 화면이 쓰고 있다고 서버에 알리는 간격(최대 5분)만큼 여유를 둠
TOKEN_IDLE_SECONDS = 35 * 60
ACCOUNT_LOGIN_METHODS = {'username'}
ACCOUNT_SIGNUP_FIELDS = ['username*', 'email', 'password1*', 'password2*']
ACCOUNT_EMAIL_VERIFICATION = 'none'
ACCOUNT_USERNAME_VALIDATORS = 'accounts.validators.username_validators'  # 새 아이디에 한글을 받지 않음

# ---------------------------------------------------------------- AI 서버 (FastAPI)
# AI 키는 ai-proxy 에만 있습니다. Django는 서버 안에서 ai-proxy 만 부릅니다.
AI_PROXY_URL = os.getenv('AI_PROXY_URL', 'http://127.0.0.1:8001')
AI_TIMEOUT = float(os.getenv('AI_TIMEOUT', '25'))  # ai-proxy 의 AI_TIMEOUT 보다 길게
COACH_AI_TIMEOUT = float(os.getenv('COACH_AI_TIMEOUT', '40'))  # 챌린지 추천 한 단계 (임베딩·도구 설명이 붙어 더 김)

# 챌린지 모임 글: 관련도 낮은 글도 저장하고 배지로만 표시 (12/19 회의).
# True 로 켜면 AI가 관련 없다고 판단한 글은 400으로 막음. AI 서버를 쓸 수 없을 때('판단 보류')는 어느 쪽이든 막지 않음
CHALLENGE_POST_BLOCK_UNRELATED = os.getenv('CHALLENGE_POST_BLOCK_UNRELATED', 'False') == 'True'

# ---------------------------------------------------------------- 외부 데이터 (추천 조합)
# 키만 넣고 `python manage.py collect_data` 를 실행하면 DB가 채워집니다. (README 참고)
# 공공데이터포털(data.go.kr): 한국소비자원 참가격 생필품 가격. '일반 인증키(Decoding)'를 넣으세요.
DATA_GO_KR_KEY = os.getenv('DATA_GO_KR_KEY', '')
PRICE_API_BASE = os.getenv('PRICE_API_BASE', 'https://apis.data.go.kr/B551919/ProductPriceInfoService')
PRICE_KIND_CLASS_CODE = os.getenv('PRICE_KIND_CLASS_CODE', 'AL')  # 기준정보 조회의 상품 소분류 코드 종류
# 한국은행 ECOS: 소비자물가지수 (통계표 901Y009)
ECOS_API_KEY = os.getenv('ECOS_API_KEY', '')
ECOS_CPI_STAT_CODE = os.getenv('ECOS_CPI_STAT_CODE', '901Y009')
# 국가통계포털 KOSIS: 가계동향조사 가구원수별 가구당 월평균 가계수지
KOSIS_API_KEY = os.getenv('KOSIS_API_KEY', '')
KOSIS_HOUSEHOLD = {
    'orgId': os.getenv('KOSIS_HOUSEHOLD_ORG_ID', '101'),
    'tblId': os.getenv('KOSIS_HOUSEHOLD_TBL_ID', 'DT_1L9U105'),  # 가구원수별 가구당 월평균 가계수지 (전국,1인이상), 2019~
    'objL1': os.getenv('KOSIS_HOUSEHOLD_OBJ_L1', 'ALL'),
    'objL2': os.getenv('KOSIS_HOUSEHOLD_OBJ_L2', 'ALL'),
    'itmId': os.getenv('KOSIS_HOUSEHOLD_ITM_ID', 'ALL'),
    'prdSe': os.getenv('KOSIS_HOUSEHOLD_PRD_SE', 'Y'),
}
EXTERNAL_API_TIMEOUT = float(os.getenv('EXTERNAL_API_TIMEOUT', '20'))
# 착한가격업소 CSV 를 찾을 폴더 (collect_data 가 자동으로 찾음)
RAW_DATA_DIR = BASE_DIR / 'data' / 'raw'
