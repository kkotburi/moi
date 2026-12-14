from django.utils import timezone
from rest_framework import serializers

from common.limits import MAX_AMOUNT

from .models import Category, Expense


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ('id', 'code', 'name', 'order', 'color')


class ExpenseSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source='category.name', read_only=True)
    category_color = serializers.CharField(source='category.color', read_only=True)

    class Meta:
        model = Expense
        fields = (
            'id', 'category', 'category_name', 'category_color', 'title', 'amount',
            'spent_on', 'is_planned', 'memo', 'created_at', 'updated_at',
        )
        read_only_fields = ('created_at', 'updated_at')
        extra_kwargs = {'amount': {'max_value': MAX_AMOUNT}}

    def validate_spent_on(self, value):
        if value > timezone.localdate():
            raise serializers.ValidationError('오늘 이후 날짜는 기록할 수 없어요.')
        return value
