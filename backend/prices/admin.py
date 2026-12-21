from django.contrib import admin

from .models import GoodPriceShop, Kind, PriceSummary, Product, ShopMenu, Store


@admin.register(Kind)
class KindAdmin(admin.ModelAdmin):
    list_display = ('code', 'name')
    search_fields = ('name',)


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ('source_id', 'name', 'kind', 'volume', 'unit')
    search_fields = ('name',)
    list_filter = ('kind',)


@admin.register(PriceSummary)
class PriceSummaryAdmin(admin.ModelAdmin):
    list_display = ('product', 'store_type', 'surveyed_on', 'median_price', 'store_count')
    list_filter = ('store_type', 'surveyed_on')


@admin.register(Store)
class StoreAdmin(admin.ModelAdmin):
    list_display = ('source_id', 'name', 'store_type', 'sido', 'sigungu', 'is_physical')
    list_filter = ('store_type', 'is_physical', 'sido')
    search_fields = ('name', 'address')


class ShopMenuInline(admin.TabularInline):
    model = ShopMenu
    extra = 0


@admin.register(GoodPriceShop)
class GoodPriceShopAdmin(admin.ModelAdmin):
    list_display = ('name', 'sido', 'sigungu', 'business_type', 'base_date')
    list_filter = ('sido', 'business_type')
    search_fields = ('name', 'address')
    inlines = [ShopMenuInline]
