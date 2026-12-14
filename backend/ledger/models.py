from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models


class Category(models.Model):
    """소비 카테고리 (가계부·시뮬레이션·챌린지가 같이 씀)

    어떤 카테고리를 둘지는 아직 정하지 않았습니다. 관리자 화면이나 fixture로 넣습니다.
    """
    code = models.CharField(max_length=30, unique=True)
    name = models.CharField(max_length=20)
    order = models.PositiveSmallIntegerField(default=0)
    color = models.CharField(max_length=7, default='#9E9E9E')

    class Meta:
        ordering = ('order', 'id')
        verbose_name_plural = 'categories'

    def __str__(self):
        return self.name


class Expense(models.Model):
    """가계부 기록 한 건"""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='expenses')
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name='expenses')
    title = models.CharField(max_length=50)
    amount = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    spent_on = models.DateField()
    is_planned = models.BooleanField(default=True, help_text='계획한 소비인가 (아니면 충동)')
    memo = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('-spent_on', '-id')
        indexes = [models.Index(fields=['user', 'spent_on'])]

    def __str__(self):
        return f'{self.spent_on} {self.title} {self.amount}원'
