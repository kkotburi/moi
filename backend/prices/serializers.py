from rest_framework import serializers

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
