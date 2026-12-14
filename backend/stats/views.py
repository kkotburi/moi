from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from common.period import parse_period

from .services import benchmark, inflation


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def analysis_benchmark(request):
    """또래(같은 가구원 수) 소비 비교 ?start=&end="""
    start, end = parse_period(request.query_params)
    return Response(benchmark(request.user, start, end))


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def analysis_inflation(request):
    """나의 물가상승률 ?start=&end= (지출 비율을 계산할 기간)"""
    start, end = parse_period(request.query_params)
    return Response(inflation(request.user, start, end))
