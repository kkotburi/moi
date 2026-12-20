from django.contrib import admin
from django.conf import settings
from django.conf.urls.static import static
from django.urls import include, path

from accounts.avatar import AvatarView

from dj_rest_auth.registration.views import RegisterView
from dj_rest_auth.views import LogoutView, PasswordChangeView, UserDetailsView

from accounts.views import PasswordCheckView, ThrottledLoginView, WithdrawView, availability

api_v1 = [
    # 회원 (회원가입, 로그인, 로그아웃, 내 정보 수정, 비밀번호 변경, 회원탈퇴)
    # 쓰는 기능만 연결 (메일 설정이 없어 비밀번호 찾기·이메일 인증 주소는 열지 않음)
    path('accounts/signup/', RegisterView.as_view(), name='rest_register'),
    path('accounts/login/', ThrottledLoginView.as_view(), name='rest_login'),
    path('accounts/logout/', LogoutView.as_view(), name='rest_logout'),
    path('accounts/user/', UserDetailsView.as_view(), name='rest_user_details'),
    path('accounts/avatar/', AvatarView.as_view()),  # 내 프로필 사진 올리기·지우기
    path('accounts/password/change/', PasswordChangeView.as_view(), name='rest_password_change'),
    path('accounts/password/check/', PasswordCheckView.as_view()),  # 탈퇴 전 비밀번호 확인
    path('accounts/withdraw/', WithdrawView.as_view()),
    path('accounts/availability/', availability),  # 가입 전 아이디·닉네임 중복 확인
    path('profiles/', include('accounts.urls')),
    # 소비 MBTI
    path('surveys/', include('surveys.urls')),
    # 가계부: categories/, expenses/, analysis/
    path('', include('ledger.urls')),
    # 시뮬레이션
    path('simulations/', include('simulations.urls')),
    # 챌린지: challenges/, recommendations/
    path('', include('challenges.urls')),
    # 커뮤니티
    path('posts/', include('community.urls')),
    # 외부 데이터: kinds/, products/, shops/ (참가격·착한가격업소)
    path('', include('prices.urls')),
    # 통계 비교: analysis/benchmark/, analysis/inflation/ (가계동향·물가지수)
    path('', include('stats.urls')),
    path('coach/', include('coach.urls')),
]

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/v1/', include(api_v1)),
]
urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)  # DEBUG 일 때만 동작
