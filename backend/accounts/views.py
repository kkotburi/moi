from django.contrib.auth import get_user_model
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from dj_rest_auth.views import LoginView

from common.throttles import LoginIPThrottle, LoginThrottle

from .serializers import ProfileSerializer, UserBriefSerializer

User = get_user_model()


class WithdrawView(APIView):
    """회원탈퇴: 비밀번호를 한 번 더 받아 확인한 뒤 계정과 관련 기록을 모두 지웁니다."""
    permission_classes = [IsAuthenticated]

    def delete(self, request):
        password = request.data.get('password', '')
        if not request.user.check_password(password):
            return Response({'password': ['비밀번호가 맞지 않아요.']}, status=status.HTTP_400_BAD_REQUEST)
        request.user.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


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
