from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from common.period import parse_period
from common.throttles import CoachThrottle

from . import recommend


@api_view(['POST'])
@permission_classes([IsAuthenticated])
@throttle_classes([CoachThrottle])
def challenge_recommendations(request):
    """소비 패턴 분석 → 챌린지 추천 Agent. 본문: {"start": "YYYY-MM-DD", "end": "YYYY-MM-DD"}

    AI 서버를 쓸 수 없어도 200 으로 규칙 기반 결과(status: fallback)를 돌려줍니다.
    """
    start, end = parse_period({'start': request.data.get('start'), 'end': request.data.get('end')}, required=True)
    return Response(recommend.recommend_challenges_run(request.user, start, end))
