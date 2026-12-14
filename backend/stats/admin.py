from django.contrib import admin

from .models import HouseholdSpending, PriceIndex


@admin.register(HouseholdSpending)
class HouseholdSpendingAdmin(admin.ModelAdmin):
    list_display = ('year', 'household_size', 'item_name', 'monthly_amount', 'source')
    list_filter = ('year', 'household_size')


@admin.register(PriceIndex)
class PriceIndexAdmin(admin.ModelAdmin):
    list_display = ('item_name', 'year_month', 'value')
    search_fields = ('item_name',)
