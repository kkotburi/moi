from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    # 관리자 계정(createsuperuser)은 닉네임 없이 만들 수 있도록 NULL 허용, 회원가입 API에서는 필수
    nickname = models.CharField(max_length=20, unique=True, null=True, blank=True)
    bio = models.CharField(max_length=200, blank=True)
    HOUSEHOLD_CHOICES = [(1, '1인'), (2, '2인'), (3, '3인 이상')]
    household_size = models.PositiveSmallIntegerField(
        choices=HOUSEHOLD_CHOICES, default=1, help_text='가구원 수 (또래 소비 비교에 사용)',
    )
    # 가장 최근 소비 MBTI 결과 (검사 제출·AI 분석 API에서만 바꿈)
    spending_type = models.ForeignKey(
        'surveys.SpendingType', null=True, blank=True,
        on_delete=models.SET_NULL, related_name='+',
    )
    followings = models.ManyToManyField(
        'self', symmetrical=False, related_name='followers', blank=True,
    )

    def __str__(self):
        return self.nickname or self.username

    def delete(self, *args, **kwargs):
        # 만든 챌린지에 다른 멤버가 있으면 방장을 넘겨서, 남은 멤버의 모임·글이 함께 지워지지 않게 함
        from django.db import transaction
        from challenges.services import hand_over_challenges

        with transaction.atomic():
            hand_over_challenges(self)
            return super().delete(*args, **kwargs)
