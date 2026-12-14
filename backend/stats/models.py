from django.db import models


class HouseholdSpending(models.Model):
    """가계동향조사: 가구원 수별 월평균 지출 (통계 항목 그대로 저장, 카테고리 묶음은 mapping.py)"""
    year = models.PositiveSmallIntegerField()
    household_size = models.PositiveSmallIntegerField(help_text='1, 2, 3 (3 = 3인 가구 값)')
    item_code = models.CharField(max_length=30)
    item_name = models.CharField(max_length=60)
    monthly_amount = models.PositiveIntegerField(help_text='월평균 지출(원)')
    source = models.CharField(max_length=50)

    class Meta:
        ordering = ('-year', 'household_size', 'item_code')
        constraints = [
            models.UniqueConstraint(fields=['year', 'household_size', 'item_code'], name='unique_household_item'),
        ]


class PriceIndex(models.Model):
    """소비자물가지수 (한국은행 ECOS 901Y009, 월별)"""
    item_code = models.CharField(max_length=30)
    item_name = models.CharField(max_length=60)
    year_month = models.DateField(help_text='매월 1일로 저장')
    value = models.DecimalField(max_digits=7, decimal_places=2)

    class Meta:
        ordering = ('item_code', 'year_month')
        constraints = [models.UniqueConstraint(fields=['item_code', 'year_month'], name='unique_price_index')]
