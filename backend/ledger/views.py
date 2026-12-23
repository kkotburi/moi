from rest_framework import generics, viewsets
from rest_framework.decorators import api_view, permission_classes
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from common.params import int_param
from common.period import parse_period

from .models import Category, Expense
from .serializers import CategorySerializer, ExpenseSerializer
from .services import daily_totals, summarize, upcoming


class CategoryListView(generics.ListAPIView):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    permission_classes = [AllowAny]
    pagination_class = None


class ExpensePagination(PageNumberPagination):
    # 무한 스크롤로 여러 쪽을 본 뒤 기록을 고치면, 보던 만큼을 한 번에 다시 불러옴
    page_size_query_param = 'page_size'
    max_page_size = 1000


class ExpenseViewSet(viewsets.ModelViewSet):
    """내 가계부 기록. ?start=2026-12-01&end=2026-12-31&category=3 으로 기간·카테고리 지정.

    남의 기록은 queryset 에서 빠지므로 404 가 납니다.
    """
    serializer_class = ExpenseSerializer
    pagination_class = ExpensePagination
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        qs = Expense.objects.filter(user=self.request.user).select_related('category')
        if self.action == 'list':
            start, end = parse_period(self.request.query_params)
            qs = qs.filter(spent_on__range=(start, end))
            category = int_param(self.request.query_params, 'category')
            if category is not None:
                qs = qs.filter(category_id=category)
        return qs

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def analysis_summary(request):
    """기간 요약: 총지출, 카테고리별 금액·비율, 계획·충동 금액, 날짜별 합계 (오늘까지), 예정 지출"""
    start, end = parse_period(request.query_params)
    data = summarize(request.user, start, end)
    data['daily'] = daily_totals(request.user, start, end)
    data['upcoming'] = upcoming(request.user)
    return Response(data)
