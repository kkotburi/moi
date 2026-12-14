from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class Challenge(models.Model):
    """사용자가 만드는 절약 챌린지 = 모임

    양식: 제목, 카테고리, 무엇을, 얼마동안(시작일~종료일), 얼마나(목표 금액·설명), 모임 설정(정원·모집 여부)
    """
    creator = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='created_challenges')
    title = models.CharField(max_length=50)
    category = models.ForeignKey(
        'ledger.Category', null=True, blank=True, on_delete=models.PROTECT, related_name='challenges',
        help_text='큰 분류 (비우면 전체)',
    )
    what = models.CharField('무엇을', max_length=100)
    description = models.TextField(blank=True)
    start_on = models.DateField('시작일')
    end_on = models.DateField('종료일')
    target_amount = models.PositiveIntegerField('얼마나 (원)', null=True, blank=True)
    target_text = models.CharField('얼마나 (설명)', max_length=100, blank=True, help_text='예: 주 3회 이하')
    # 모임 설정
    max_members = models.PositiveSmallIntegerField(null=True, blank=True, help_text='비우면 정원 없음')
    is_recruiting = models.BooleanField(default=True)
    members = models.ManyToManyField(
        settings.AUTH_USER_MODEL, through='Membership', related_name='joined_challenges',
    )
    like_users = models.ManyToManyField(settings.AUTH_USER_MODEL, related_name='liked_challenges', blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('-created_at',)

    def __str__(self):
        return self.title

    def clean(self):
        if self.start_on and self.end_on and self.start_on > self.end_on:
            raise ValidationError({'end_on': '종료일은 시작일보다 같거나 늦어야 해요.'})

    @property
    def duration_days(self):
        return (self.end_on - self.start_on).days + 1

    @property
    def status(self):
        today = timezone.localdate()
        if today < self.start_on:
            return 'upcoming'
        if today > self.end_on:
            return 'ended'
        return 'ongoing'


class Membership(models.Model):
    challenge = models.ForeignKey(Challenge, on_delete=models.CASCADE, related_name='memberships')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='memberships')
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('joined_at',)
        constraints = [models.UniqueConstraint(fields=['challenge', 'user'], name='unique_membership')]


class ChallengePost(models.Model):
    """모임 게시글 (모임 멤버만 작성). 작성·수정할 때 AI가 챌린지와 관련 있는지 판단합니다."""
    RELEVANCE_RELATED = 'related'
    RELEVANCE_UNRELATED = 'unrelated'
    RELEVANCE_UNKNOWN = 'unknown'
    RELEVANCE_CHOICES = [
        (RELEVANCE_RELATED, '관련 있음'),
        (RELEVANCE_UNRELATED, '관련 없음'),
        (RELEVANCE_UNKNOWN, '판단 보류'),
    ]

    challenge = models.ForeignKey(Challenge, on_delete=models.CASCADE, related_name='posts')
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='challenge_posts')
    title = models.CharField(max_length=100)
    content = models.TextField()
    relevance = models.CharField(max_length=10, choices=RELEVANCE_CHOICES, default=RELEVANCE_UNKNOWN)
    relevance_reason = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('-created_at',)


class ChallengeComment(models.Model):
    """모임 게시글 댓글 (로그인한 사람은 누구나)"""
    post = models.ForeignKey(ChallengePost, on_delete=models.CASCADE, related_name='comments')
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='challenge_comments')
    content = models.CharField(max_length=300)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('created_at',)
