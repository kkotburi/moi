from django.db.models import Min, Q
from django.shortcuts import get_object_or_404
from rest_framework import generics
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .models import GoodPriceShop, Kind, PriceSummary, Product
from .serializers import KindSerializer, PriceSummarySerializer, ProductSerializer, ShopSerializer
from .services import BUSINESS_GROUPS, RESTAURANT_TYPES, alternatives, business_group_options, price_table


class KindListView(generics.ListAPIView):
    queryset = Kind.objects.all()
    serializer_class = KindSerializer
    permission_classes = [AllowAny]
    pagination_class = None


class ProductListView(generics.ListAPIView):
    """상품 목록 ?search=라면&kind=3"""
    serializer_class = ProductSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        qs = Product.objects.select_related('kind')
        params = self.request.query_params
        if params.get('search'):
            qs = qs.filter(Q(name__icontains=params['search']) | Q(kind__name__icontains=params['search']))
        if params.get('kind'):
            qs = qs.filter(kind_id=params['kind'])
        return qs


@api_view(['GET'])
@permission_classes([AllowAny])
def product_detail(request, pk):
    """상품 상세: 최근 조사일의 매장 종류별 가격, 조사일별 가격 변화, 더 싼 상품"""
    product = get_object_or_404(Product.objects.select_related('kind'), pk=pk)
    base_date, rows = price_table(product)
    history = (
        PriceSummary.objects.filter(product=product)
        .values('surveyed_on').annotate(price=Min('median_price')).order_by('surveyed_on')
    )
    alt_date, base, found = alternatives(product)
    return Response({
        'product': ProductSerializer(product).data,
        'surveyed_on': base_date,
        'prices': PriceSummarySerializer(rows, many=True).data,
        'history': list(history),
        'alternatives': {
            'surveyed_on': alt_date,
            'base': base,
            'items': [
                {'product': ProductSerializer(item['product']).data, 'price': item['price'],
                 'unit_price': item['unit_price']}
                for item in found
            ],
        },
    })


class ShopListView(generics.ListAPIView):
    """착한가격업소 ?sido=경상북도,대구광역시&sigungu=구미시&business_type=한식&max_price=8000&q=&restaurant=true

    business_type 은 화면 업종 묶음('이·미용')이나 원본 업종('미용업')을 받습니다.
    max_price 는 대표 메뉴(1번) 가격 기준입니다.
    """
    serializer_class = ShopSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        qs = GoodPriceShop.objects.prefetch_related('menus')
        params = self.request.query_params
        if params.get('sido'):
            qs = qs.filter(sido__in=[s for s in params['sido'].split(',') if s])
        if params.get('sigungu'):
            qs = qs.filter(sigungu=params['sigungu'])
        if params.get('business_type'):
            picked = params['business_type']
            qs = qs.filter(business_type__in=BUSINESS_GROUPS.get(picked, [picked]))
        elif params.get('restaurant') == 'true':
            qs = qs.filter(business_type__in=RESTAURANT_TYPES)
        if params.get('q'):
            qs = qs.filter(Q(name__icontains=params['q']) | Q(menus__name__icontains=params['q'])).distinct()
        if params.get('max_price', '').isdigit():
            qs = qs.filter(menus__order=1, menus__price__lte=int(params['max_price'])).distinct()
        return qs


class ShopDetailView(generics.RetrieveAPIView):
    queryset = GoodPriceShop.objects.prefetch_related('menus')
    serializer_class = ShopSerializer
    permission_classes = [AllowAny]


@api_view(['GET'])
@permission_classes([AllowAny])
def shop_filters(request):
    """식당 찾기 화면의 선택지: 시도, (시도를 주면) 시군구, 업종 묶음"""
    sido = request.query_params.get('sido')
    sigungu = []
    if sido:
        sigungu = list(GoodPriceShop.objects.filter(sido__in=sido.split(','))
                       .values_list('sigungu', flat=True).distinct().order_by('sigungu'))
    return Response({
        'sido': list(GoodPriceShop.objects.values_list('sido', flat=True).distinct().order_by('sido')),
        'sigungu': sigungu,
        'business_type': business_group_options(
            GoodPriceShop.objects.order_by().values_list('business_type', flat=True).distinct()),
        'restaurant_types': RESTAURANT_TYPES,
    })
