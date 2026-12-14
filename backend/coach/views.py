from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from common.ai import AIUnavailable
from common.throttles import CoachThrottle

from . import agent
from .serializers import AskSerializer


@api_view(['POST'])
@permission_classes([IsAuthenticated])
@throttle_classes([CoachThrottle])
def ask(request):
    """AI 소비 코치에게 질문. 본문: {"message": "...", "history": [{"role": "user"|"assistant", "content": "..."}]}"""
    form = AskSerializer(data=request.data)
    if not form.is_valid():
        raise ValidationError(form.errors)
    try:
        result = agent.answer(request.user, form.validated_data['message'], form.validated_data['history'])
    except AIUnavailable:
        return Response({'detail': 'AI 서버에 연결할 수 없어요. 잠시 후 다시 시도해 주세요.'}, status=503)
    return Response(result)
