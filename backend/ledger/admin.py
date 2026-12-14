from django.contrib import admin

from .models import Category, Expense


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('order', 'code', 'name', 'color')
    list_display_links = ('code',)


@admin.register(Expense)
class ExpenseAdmin(admin.ModelAdmin):
    list_display = ('spent_on', 'user', 'category', 'title', 'amount', 'is_planned')
    list_filter = ('category', 'is_planned')
