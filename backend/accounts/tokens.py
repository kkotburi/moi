"""로그인 토큰: 오래 쓰지 않으면 만료.

화면은 30분 동안 쓰지 않으면 스스로 로그아웃합니다. 탭을 그냥 닫으면 서버는 알 수 없으므로,
서버도 마지막으로 쓴 때부터 settings.TOKEN_IDLE_SECONDS 가 지난 토큰은 지우고 401 을 돌려줍니다.
토큰은 사용자마다 하나라서 마지막 사용 시각도 사용자에 적습니다.
"""
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.authentication import TokenAuthentication
from rest_framework.exceptions import AuthenticationFailed

RECORD_EVERY = timedelta(seconds=30)  # 요청마다 DB에 쓰지 않도록


def _idle(token, user):
    return timezone.now() - (user.token_used_at or token.created)


def _expired(token, user):
    return _idle(token, user) > timedelta(seconds=settings.TOKEN_IDLE_SECONDS)


def _record(user):
    user.token_used_at = timezone.now()
    get_user_model().objects.filter(pk=user.pk).update(token_used_at=user.token_used_at)


class IdleTokenAuthentication(TokenAuthentication):
    def authenticate_credentials(self, key):
        user, token = super().authenticate_credentials(key)
        if _expired(token, user):
            token.delete()
            raise AuthenticationFailed('오래 쓰지 않아 로그아웃됐어요. 다시 로그인해 주세요.')
        if user.token_used_at is None or _idle(token, user) > RECORD_EVERY:
            _record(user)
        return user, token


def create_token(token_model, user, serializer):
    """로그인·가입할 때 토큰 발급. 만료된 토큰은 되살리지 않고 새로 만듦"""
    token, created = token_model.objects.get_or_create(user=user)
    if not created and _expired(token, user):
        token.delete()
        token = token_model.objects.create(user=user)
    _record(user)
    return token
