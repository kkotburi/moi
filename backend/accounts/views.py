from django.contrib.auth import get_user_model
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.authtoken.models import Token
from dj_rest_auth.views import LoginView, PasswordChangeView

from allauth.account.adapter import get_adapter
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction

from common.throttles import AvailabilityThrottle, LoginIPThrottle, LoginThrottle, PasswordCheckThrottle

from .serializers import ProfileSerializer, UserBriefSerializer
from .tokens import create_token

User = get_user_model()


def _wrong_password(request):
    """본문의 password 가 내 비밀번호와 다르면 400 응답, 맞으면 None"""
    password = request.data.get('password', '')
    if isinstance(password, str) and request.user.check_password(password):
        return None
    return Response({'password': ['비밀번호가 맞지 않아요.']}, status=status.HTTP_400_BAD_REQUEST)


class PasswordCheckView(APIView):
    """비밀번호가 맞는지만 확인 (12/19 유저테스트 프로필 9): 맞으면 204, 틀리면 400.

    설정 화면이 이 결과로 탈퇴 버튼을 켭니다. 실제 탈퇴도 비밀번호를 다시 확인합니다.
    """
    permission_classes = [IsAuthenticated]
    throttle_classes = [PasswordCheckThrottle]

    def post(self, request):
        return _wrong_password(request) or Response(status=status.HTTP_204_NO_CONTENT)


class RenewingPasswordChangeView(PasswordChangeView):
    """비밀번호 변경: 예전 토큰을 지워 다른 기기를 모두 로그아웃시키고, 바꾼 기기가 이어서 쓸 새 토큰(key)을 돌려줌.

    현재 비밀번호를 계속 바꿔 넣지 못하게 비밀번호 확인·탈퇴와 시도 횟수를 함께 셉니다.
    """
    throttle_classes = [PasswordCheckThrottle]

    def post(self, request, *args, **kwargs):
        with transaction.atomic():  # 비밀번호만 바뀌고 예전 토큰이 남는 일이 없게
            response = super().post(request, *args, **kwargs)
            Token.objects.filter(user=request.user).delete()
            response.data['key'] = create_token(Token, request.user, None).key
        return response


class WithdrawView(APIView):
    """회원탈퇴: 비밀번호를 한 번 더 받아 확인한 뒤 계정과 관련 기록을 모두 지웁니다."""
    permission_classes = [IsAuthenticated]
    throttle_classes = [PasswordCheckThrottle]

    def delete(self, request):
        wrong = _wrong_password(request)
        if wrong:
            return wrong
        request.user.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


def _username_result(value):
    if User.objects.filter(username__iexact=value).exists():  # 가입할 때와 같게 대소문자를 가리지 않음
        return {'available': False, 'message': '이미 사용 중인 아이디예요.'}
    try:
        get_adapter().clean_username(value)  # 가입할 때와 같은 형식 검사
    except DjangoValidationError as e:
        return {'available': False, 'message': e.messages[0]}
    return {'available': True, 'message': '사용할 수 있는 아이디예요.'}


def _nickname_result(value):
    if len(value) > 20:
        return {'available': False, 'message': '닉네임은 20자까지 쓸 수 있어요.'}
    if User.objects.filter(nickname=value).exists():
        return {'available': False, 'message': '이미 사용 중인 닉네임이에요.'}
    return {'available': True, 'message': '사용할 수 있는 닉네임이에요.'}


@api_view(['GET'])
@permission_classes([])
@throttle_classes([AvailabilityThrottle])
def availability(request):
    """가입 전에 아이디·닉네임을 쓸 수 있는지 미리 확인 (12/19 회의 유저 5): ?username=&nickname=

    보낸 것만 확인해서 {"username": {"available": bool, "message": "..."}} 처럼 돌려줍니다.
    실제 가입(accounts/signup/)도 같은 검사를 다시 하므로 여기 결과는 안내용입니다.
    """
    result = {}
    for field, check in (('username', _username_result), ('nickname', _nickname_result)):
        if field in request.query_params:
            value = request.query_params[field].strip()
            result[field] = check(value) if value else {'available': False, 'message': '입력해 주세요.'}
    if not result:
        return Response({'detail': 'username 이나 nickname 을 보내 주세요.'}, status=status.HTTP_400_BAD_REQUEST)
    return Response(result)


@api_view(['GET'])
def profile_detail(request, username):
    person = get_object_or_404(User, username=username)
    return Response(ProfileSerializer(person, context={'request': request}).data)


@api_view(['POST', 'DELETE'])
@permission_classes([IsAuthenticated])
def follow(request, username):
    person = get_object_or_404(User, username=username)
    if person == request.user:
        return Response({'detail': '자기 자신은 팔로우할 수 없어요.'}, status=status.HTTP_400_BAD_REQUEST)
    is_following = request.user.followings.filter(pk=person.pk).exists()
    if request.method == 'POST':
        if is_following:
            return Response({'detail': '이미 팔로우하고 있어요.'}, status=status.HTTP_409_CONFLICT)
        request.user.followings.add(person)
        return Response({'follower_count': person.followers.count()}, status=status.HTTP_201_CREATED)
    if not is_following:
        return Response({'detail': '팔로우하고 있지 않아요.'}, status=status.HTTP_404_NOT_FOUND)
    request.user.followings.remove(person)
    return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(['GET'])
def followers(request, username):
    person = get_object_or_404(User, username=username)
    return Response(UserBriefSerializer(person.followers.all(), many=True).data)


@api_view(['GET'])
def followings(request, username):
    person = get_object_or_404(User, username=username)
    return Response(UserBriefSerializer(person.followings.all(), many=True).data)


class ThrottledLoginView(LoginView):
    """로그인: 시도 횟수 제한 (settings 의 login, login_ip)"""
    throttle_classes = [LoginThrottle, LoginIPThrottle]
