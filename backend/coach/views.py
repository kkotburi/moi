from rest_framework.decorators import api_view, permission_classes, throttle_classes
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from common.ai import AIUnavailable
from common.period import parse_period
from common.throttles import CoachThrottle

from . import agent, recommend
from .models import AgentRun
from .serializers import AgentRunDetailSerializer, AgentRunSerializer, AskSerializer


@api_view(['POST'])
@permission_classes([IsAuthenticated])
@throttle_classes([CoachThrottle])
def ask(request):
    """AI 소비 코치에게 질문. 본문: {"message": "...", "history": [{"role": "user"|"assistant", "content": "..."}]}"""
    form = AskSerializer(data=request.data)
    if not form.is_valid():
        raise ValidationError(form.errors)
    message = form.validated_data['message']
    try:
        result = agent.answer(request.user, message, form.validated_data['history'])
    except AIUnavailable:
        AgentRun.objects.create(user=request.user, kind=AgentRun.KIND_CHAT, status=AgentRun.STATUS_ERROR,
                                input={'message': message}, output={'detail': 'AI 서버 연결 실패'})
        return Response({'detail': 'AI 서버에 연결할 수 없어요. 잠시 후 다시 시도해 주세요.'}, status=503)
    AgentRun.objects.create(user=request.user, kind=AgentRun.KIND_CHAT, status=AgentRun.STATUS_OK,
                            input={'message': message}, steps=result['steps'], usage=result['usage'],
                            output={'answer': result['answer'], 'links': result['links']})
    return Response(result)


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
