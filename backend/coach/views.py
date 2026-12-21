from rest_framework.decorators import api_view, permission_classes, throttle_classes
from django.shortcuts import get_object_or_404
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from common.period import parse_period
from common.throttles import CoachThrottle

from . import recommend
from .models import AgentRun
from .serializers import AgentRunDetailSerializer, AgentRunSerializer


@api_view(['POST'])
@permission_classes([IsAuthenticated])
@throttle_classes([CoachThrottle])
def challenge_recommendations(request):
    """소비 패턴 분석 → 챌린지 추천 Agent. 본문: {"start": "YYYY-MM-DD", "end": "YYYY-MM-DD"}

    AI 서버를 쓸 수 없어도 200 으로 규칙 기반 결과(status: fallback)를 돌려줍니다.
    """
    start, end = parse_period({'start': request.data.get('start'), 'end': request.data.get('end')}, required=True)
    return Response(recommend.recommend_challenges_run(request.user, start, end))


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def runs(request):
    """본인 Agent 실행 기록 (최근 20개, ?kind= 로 거르기)"""
    qs = AgentRun.objects.filter(user=request.user)
    kind = request.query_params.get('kind')
    if kind:
        qs = qs.filter(kind=kind)
    return Response(AgentRunSerializer(qs[:20], many=True).data)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def run_detail(request, pk):
    return Response(AgentRunDetailSerializer(get_object_or_404(AgentRun, pk=pk, user=request.user)).data)
