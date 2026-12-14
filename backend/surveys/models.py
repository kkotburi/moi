from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class SpendingType(models.Model):
    """소비 MBTI 유형. 유형 이름·설명은 아직 정하지 않아 관리자 화면이나 fixture로 넣습니다."""
    code = models.CharField(max_length=10, unique=True, help_text='예: PSIE (축 순서대로 글자를 이어 붙인 값)')
    name = models.CharField(max_length=30)
    summary = models.CharField(max_length=200, blank=True)
    description = models.TextField(blank=True)

    def __str__(self):
        return f'{self.code} {self.name}'


class SurveyAxis(models.Model):
    """MBTI 한 축. 예: 계획(P) ↔ 즉흥(I). 축의 개수와 순서가 유형 코드를 정합니다."""
    order = models.PositiveSmallIntegerField(unique=True)
    name = models.CharField(max_length=30)
    left_letter = models.CharField(max_length=1)
    right_letter = models.CharField(max_length=1)
    left_label = models.CharField(max_length=20, blank=True)
    right_label = models.CharField(max_length=20, blank=True)

    class Meta:
        ordering = ('order',)
        verbose_name_plural = 'survey axes'

    def __str__(self):
        return f'{self.left_letter}/{self.right_letter} {self.name}'


class SurveyQuestion(models.Model):
    """간이 검사 문항. '그렇다'에 가까울수록 agree_letter 쪽 점수가 올라갑니다."""
    axis = models.ForeignKey(SurveyAxis, on_delete=models.CASCADE, related_name='questions')
    order = models.PositiveSmallIntegerField(unique=True)
    content = models.CharField(max_length=200)
    agree_letter = models.CharField(max_length=1)

    class Meta:
        ordering = ('order',)

    def clean(self):
        if self.agree_letter not in (self.axis.left_letter, self.axis.right_letter):
            raise ValidationError({'agree_letter': '축의 두 글자 중 하나여야 해요.'})

    def __str__(self):
        return f'{self.order}. {self.content}'


class SurveyResult(models.Model):
    """MBTI 판단 결과 (다시 하면 새로 쌓임)"""
    SOURCE_QUIZ = 'quiz'
    SOURCE_LEDGER_AI = 'ledger_ai'
    SOURCE_CHOICES = [
        (SOURCE_QUIZ, '간이 검사'),
        (SOURCE_LEDGER_AI, '가계부 AI 분석'),
    ]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='survey_results')
    spending_type = models.ForeignKey(SpendingType, on_delete=models.PROTECT, related_name='results')
    source = models.CharField(max_length=10, choices=SOURCE_CHOICES)
    answers = models.JSONField(null=True, blank=True, help_text='간이 검사: {"문항 id": 1~4}')
    axis_scores = models.JSONField(null=True, blank=True, help_text='{"P": 5, "I": 2, ...}')
    reason = models.TextField(blank=True, help_text='AI 분석일 때 판단 이유')
    period_start = models.DateField(null=True, blank=True)
    period_end = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('-created_at',)
