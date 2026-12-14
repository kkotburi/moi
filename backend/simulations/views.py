from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from common.period import parse_period

from .models import Simulation, SimulationItem
from .serializers import SimulationInputSerializer, SimulationSerializer
from .services import calculate


def _calculate_from_request(request):
    form = SimulationInputSerializer(data=request.data)
    form.is_valid(raise_exception=True)
    data = form.validated_data
    start, end = parse_period(
        {'start': data['start'].isoformat(), 'end': data['end'].isoformat()}, required=True,
    )
    return data, calculate(request.user, start, end, data['items'])


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def preview(request):
    """저장하지 않고 계산만 합니다."""
    _data, result = _calculate_from_request(request)
    return Response(result)


@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated])
def simulation_list(request):
    if request.method == 'GET':
        qs = Simulation.objects.filter(user=request.user).prefetch_related('items__category')
        paginator = PageNumberPagination()
        page = paginator.paginate_queryset(qs, request)
        return paginator.get_paginated_response(SimulationSerializer(page, many=True).data)

    data, result = _calculate_from_request(request)
    if not data.get('title'):
        raise ValidationError({'title': '제목을 입력해 주세요.'})
    with transaction.atomic():
        simulation = Simulation.objects.create(
            user=request.user, title=data['title'], start_on=data['start'], end_on=data['end'],
        )
        SimulationItem.objects.bulk_create([
            SimulationItem(
                simulation=simulation, category_id=item['category'],
                past_amount=item['past_amount'], target_amount=item['target_amount'],
            )
            for item in result['items']
        ])
    body = SimulationSerializer(simulation).data
    body['result'] = result
    return Response(body, status=status.HTTP_201_CREATED)


@api_view(['GET', 'DELETE'])
@permission_classes([IsAuthenticated])
def simulation_detail(request, pk):
    simulation = get_object_or_404(Simulation, pk=pk, user=request.user)
    if request.method == 'DELETE':
        simulation.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
    return Response(SimulationSerializer(simulation).data)
