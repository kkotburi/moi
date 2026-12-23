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
    # 내가 고정비로 보는 카테고리 code 목록 (12/20 결정). 비어 있으면(None) 기본값(주거·공과금·통신·보험·구독·교육).
    # 고정비는 줄이기 추천·시뮬레이션·규칙 챌린지에서 빠짐: ledger.patterns.fixed_cost_codes()
    fixed_cost_codes = models.JSONField('고정비 카테고리', null=True, blank=True)
    # 프로필 사진: accounts/avatar.py 가 256px JPEG로 다시 저장한 파일만 들어옴
    avatar = models.ImageField('프로필 사진', upload_to='avatars/', blank=True)
    # 오래 쓰지 않은 로그인을 끊는 데 씀 (accounts/tokens.py)
    token_used_at = models.DateTimeField('토큰을 마지막으로 쓴 때', null=True, blank=True, editable=False)
    followings = models.ManyToManyField(
        'self', symmetrical=False, related_name='followers', blank=True,
    )

    def __str__(self):
        return self.nickname or self.username

    def delete(self, *args, **kwargs):
        # 만든 챌린지에 다른 멤버가 있으면 방장을 넘겨서, 남은 멤버의 모임·글이 함께 지워지지 않게 함
        from django.db import transaction
        from challenges.services import hand_over_challenges

        avatar = self.avatar.name
        with transaction.atomic():
            hand_over_challenges(self)
            result = super().delete(*args, **kwargs)
        if avatar:  # 탈퇴하면 프로필 사진 파일도 지움
            self.avatar.storage.delete(avatar)
        return result
