from django.conf import settings
from django.db import models


class Simulation(models.Model):
    """저장한 절약 시뮬레이션. 지난 기간(start_on~end_on)의 실제 지출을 기준으로 계산합니다."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='simulations')
    title = models.CharField(max_length=50)
    start_on = models.DateField()
    end_on = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('-created_at',)

    def __str__(self):
        return self.title


class SimulationItem(models.Model):
    """카테고리 하나의 '지난 기간 실제 금액 → 목표 금액' (횟수가 아니라 가격 기준)

    past_amount 는 저장할 때의 값을 그대로 남깁니다. (나중에 가계부를 고쳐도 결과가 바뀌지 않도록)
    """
    simulation = models.ForeignKey(Simulation, on_delete=models.CASCADE, related_name='items')
    category = models.ForeignKey(
        'ledger.Category', null=True, blank=True, on_delete=models.PROTECT,
        help_text='비어 있으면 전체 지출',
    )
    past_amount = models.PositiveIntegerField()
    target_amount = models.PositiveIntegerField()

    @property
    def saving(self):
        return self.past_amount - self.target_amount
