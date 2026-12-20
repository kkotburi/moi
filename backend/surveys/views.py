from rest_framework import generics, status
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from common.period import parse_period
from common.throttles import AIThrottle

from .models import SpendingType, SurveyAxis, SurveyQuestion, SurveyResult
from .serializers import (
    LedgerAnalysisSerializer, QuizSubmitSerializer, SpendingTypeSerializer,
    SurveyAxisSerializer, SurveyQuestionSerializer, SurveyResultSerializer,
)
from .services import analyze_ledger, find_type, score_answers


@api_view(['GET'])
@permission_classes([AllowAny])
def questions(request):
    """간이 검사 문항과 축 목록"""
    return Response({
        'axes': SurveyAxisSerializer(SurveyAxis.objects.all(), many=True).data,
        'questions': SurveyQuestionSerializer(SurveyQuestion.objects.all(), many=True).data,
    })


class SpendingTypeListView(generics.ListAPIView):
    queryset = SpendingType.objects.all()
    serializer_class = SpendingTypeSerializer
    permission_classes = [AllowAny]
    pagination_class = None


class SpendingTypeDetailView(generics.RetrieveAPIView):
    queryset = SpendingType.objects.all()
    serializer_class = SpendingTypeSerializer
    permission_classes = [AllowAny]
    lookup_field = 'code'


@api_view(['POST'])
@permission_classes([AllowAny])
def preview(request):
    """간이 검사 결과만 계산 (저장하지 않음) — 로그인 전에 검사해 보는 사람용 (12/19 회의 유저 2)

    본문: {"answers": {"문항 id": 1~4}}. 가입한 뒤 같은 답을 results/ 로 보내면 그때 저장됩니다.
    """
    form = QuizSubmitSerializer(data=request.data)
    form.is_valid(raise_exception=True)
    code, scores = score_answers(form.validated_data['answers'])
    return Response({'spending_type': SpendingTypeSerializer(find_type(code)).data, 'axis_scores': scores})


class ResultListCreateView(generics.ListCreateAPIView):
    """GET: 내 MBTI 기록 / POST: 간이 검사 제출"""
    serializer_class = SurveyResultSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return SurveyResult.objects.filter(user=self.request.user).select_related('spending_type')

    def create(self, request, *args, **kwargs):
        form = QuizSubmitSerializer(data=request.data)
        form.is_valid(raise_exception=True)
        code, scores = score_answers(form.validated_data['answers'])
        spending_type = find_type(code)
        result = SurveyResult.objects.create(
            user=request.user, spending_type=spending_type, source=SurveyResult.SOURCE_QUIZ,
            answers=form.validated_data['answers'], axis_scores=scores,
        )
        request.user.spending_type = spending_type
        request.user.save(update_fields=['spending_type'])
        return Response(SurveyResultSerializer(result).data, status=status.HTTP_201_CREATED)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
@throttle_classes([AIThrottle])
def ledger_analysis(request):
    """가계부 데이터 기반 AI 소비 MBTI 판단. 본문: {"start": "2026-11-01", "end": "2026-11-30"}"""
    form = LedgerAnalysisSerializer(data=request.data)
    form.is_valid(raise_exception=True)
    start, end = parse_period(
        {'start': form.validated_data['start'].isoformat(), 'end': form.validated_data['end'].isoformat()},
        required=True,
    )
    spending_type, reason, _summary = analyze_ledger(request.user, start, end)
    result = SurveyResult.objects.create(
        user=request.user, spending_type=spending_type, source=SurveyResult.SOURCE_LEDGER_AI,
        reason=reason, period_start=start, period_end=end,
    )
    request.user.spending_type = spending_type
    request.user.save(update_fields=['spending_type'])
    return Response(SurveyResultSerializer(result).data, status=status.HTTP_201_CREATED)
