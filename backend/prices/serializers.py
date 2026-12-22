from rest_framework import serializers

from common.limits import MAX_AMOUNT

from . import nearby
from .geo import LAT_RANGE, LNG_RANGE
from .models import GoodPriceShop, Kind, PriceSummary, Product, ShopMenu
from .services import business_group, latest_date, representative_price, unit_price


class KindSerializer(serializers.ModelSerializer):
    class Meta:
        model = Kind
        fields = ('id', 'code', 'name')


class ProductSerializer(serializers.ModelSerializer):
    kind_name = serializers.CharField(source='kind.name', read_only=True)
    unit_display = serializers.CharField(source='get_unit_display', read_only=True)
    latest = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = ('id', 'source_id', 'name', 'kind', 'kind_name', 'maker', 'volume', 'unit', 'unit_display', 'latest')

    def get_latest(self, obj):
        day = latest_date(obj)
        if day is None:
            return None
        price = representative_price(obj, day)
        return {'surveyed_on': day, 'price': price, 'unit_price': unit_price(price, obj)}


class PriceSummarySerializer(serializers.ModelSerializer):
    store_type_display = serializers.CharField(source='get_store_type_display', read_only=True)

    class Meta:
        model = PriceSummary
        fields = ('store_type', 'store_type_display', 'surveyed_on', 'min_price', 'median_price',
                  'max_price', 'sale_min_price', 'store_count')


class ShopMenuSerializer(serializers.ModelSerializer):
    class Meta:
        model = ShopMenu
        fields = ('order', 'name', 'price')


class ShopSerializer(serializers.ModelSerializer):
    menus = ShopMenuSerializer(many=True, read_only=True)
    business_group = serializers.SerializerMethodField()

    class Meta:
        model = GoodPriceShop
        fields = ('id', 'name', 'sido', 'sigungu', 'business_type', 'business_group', 'address', 'base_date', 'menus')

    def get_business_group(self, obj):
        return business_group(obj.business_type)


# ------------------------------------------------------------------ 주변 절약 판매처 추천: 주소에 붙은 조건 확인
class NearbyPlaceQuery(serializers.Serializer):
    """지역(sido, sigungu)과 내 위치(lat, lng) 중 하나로만 찾음. 확인한 값은 place 에 모음"""
    default_radius = 3

    sido = serializers.CharField(max_length=20, required=False)
    sigungu = serializers.CharField(max_length=30, required=False)
    # 화면이 소수점 셋째 자리(약 100m)로 줄여서 보냄. 더 자세한 위치는 받지 않음
    lat = serializers.DecimalField(max_digits=5, decimal_places=3, min_value=LAT_RANGE[0], max_value=LAT_RANGE[1],
                                   required=False)
    lng = serializers.DecimalField(max_digits=6, decimal_places=3, min_value=LNG_RANGE[0], max_value=LNG_RANGE[1],
                                   required=False)
    radius_km = serializers.ChoiceField(choices=[3, 5, 10, 20], required=False)

    def validate(self, attrs):
        location = {key: attrs.pop(key) for key in ('lat', 'lng') if key in attrs}
        region = {key: attrs.pop(key) for key in ('sido', 'sigungu') if key in attrs}
        radius_km = int(attrs.pop('radius_km', self.default_radius))
        if location and region:
            raise serializers.ValidationError({'sido': '지역과 현재 위치 중 하나로만 찾을 수 있어요.'})
        if location:
            if len(location) != 2:
                raise serializers.ValidationError({'lat': '현재 위치를 다시 확인해 주세요.'})
            attrs['place'] = {**location, 'radius_km': radius_km}
            return attrs
        if len(region) != 2:
            raise serializers.ValidationError({'sigungu': '시·도와 시·군·구를 함께 골라 주세요.'})
        if not nearby.region_exists(**region):
            raise serializers.ValidationError({'sigungu': '없는 지역이에요. 지역을 다시 골라 주세요.'})
        attrs['place'] = region
        return attrs


class NearbyQuery(NearbyPlaceQuery):
    my_price = serializers.IntegerField(min_value=1, max_value=MAX_AMOUNT, required=False)
    mode = serializers.ChoiceField(choices=['cheapest', 'balanced', 'nearest'], required=False)
    limit = serializers.IntegerField(min_value=1, max_value=30, default=10)

    def validate(self, attrs):
        attrs = super().validate(attrs)
        by_location = nearby.is_location(attrs['place'])
        attrs.setdefault('mode', 'balanced' if by_location else 'cheapest')
        if not by_location and attrs['mode'] != 'cheapest':
            raise serializers.ValidationError({'mode': '지역 검색은 최저가 순만 볼 수 있어요.'})
        return attrs


class NearbyProductQuery(NearbyQuery):
    default_radius = 10  # 조사 매장이 드물어서 넓게

    product = serializers.IntegerField(min_value=1)


class BusinessTypeMixin(serializers.Serializer):
    business_type = serializers.CharField(max_length=30)

    def validate_business_type(self, value):
        if not nearby.business_types(value):
            raise serializers.ValidationError('없는 업종이에요. 업종을 다시 골라 주세요.')
        return value


class NearbyShopQuery(BusinessTypeMixin, NearbyQuery):
    q = serializers.CharField(max_length=50)


class NearbyMenuQuery(BusinessTypeMixin, NearbyPlaceQuery):
    pass


class SavingTipsQuery(serializers.Serializer):
    category = serializers.CharField(max_length=30)
    # 목표 금액. 내 지출에서 나온 값이라 접속 로그에서 가려지는 이름(common/logs.py)을 씀
    my_price = serializers.IntegerField(min_value=1, max_value=MAX_AMOUNT)
    sido = serializers.CharField(max_length=20, required=False)
    sigungu = serializers.CharField(max_length=30, required=False)

    def validate(self, attrs):
        region = {key: attrs.pop(key) for key in ('sido', 'sigungu') if key in attrs}
        if len(region) == 1:
            raise serializers.ValidationError({'sigungu': '시·도와 시·군·구를 함께 골라 주세요.'})
        if region and not nearby.region_exists(**region):
            raise serializers.ValidationError({'sigungu': '없는 지역이에요. 지역을 다시 골라 주세요.'})
        attrs['region'] = region or None
        return attrs
