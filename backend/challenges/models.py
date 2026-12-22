from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.db.models.signals import post_delete
from django.dispatch import receiver
from django.utils import timezone


class Challenge(models.Model):
    """사용자가 만드는 절약 챌린지 = 모임

    양식: 제목, 카테고리, 무엇을, 얼마동안(시작일~종료일), 얼마나(목표 금액 또는 목표 횟수 중 하나), 모임 설정(정원·모집 여부)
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
    # 목표 횟수 (12/19 회의: 금액과 횟수 중 하나를 고름). 기준은 하루·일주일·기간 전체
    target_count = models.PositiveSmallIntegerField('얼마나 (횟수)', null=True, blank=True)
    target_count_unit = models.CharField('횟수 기준', max_length=10, blank=True, choices=[
        ('day', '하루'),
        ('week', '일주일'),
        ('total', '기간 전체'),
    ])
    # 모임 설정
    max_members = models.PositiveSmallIntegerField(null=True, blank=True, help_text='비우면 정원 없음')
    is_recruiting = models.BooleanField(default=True)
    is_solo = models.BooleanField('혼자 하기', default=False, help_text='모집하지 않고 정원 1명, 글은 모두 비공개 메모')
    # 일일 기록 규칙 (시뮬레이션·AI 추천으로 만든 챌린지). 비우면 위의 목표로 성공을 판정함. 값 계산·검증은 challenges/rules.py
    rule_type = models.CharField('기록 규칙', max_length=20, blank=True, choices=[
        ('max_unit_price', '결제 1건 가격 상한'),
        ('max_count', '하루 결제 횟수 상한'),
        ('max_daily_amount', '하루 지출 상한'),
    ])
    rule_value = models.PositiveIntegerField('규칙 목표값', null=True, blank=True)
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
    def has_calendar(self):
        """성공 캘린더가 있는지: 하루 규칙이나 목표(금액·횟수)가 있으면 매일 기록할 수 있음. 판정은 challenges/logs.py"""
        return bool(self.rule_type or self.target_amount or self.target_count is not None)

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
    joined_at = models.DateTimeField(default=timezone.now, help_text='다시 참여하면 그때로 바뀜')
    left_at = models.DateTimeField(null=True, blank=True, help_text='모임을 나간 시각 (비어 있으면 활동 중)')

    class Meta:
        ordering = ('joined_at',)
        constraints = [models.UniqueConstraint(fields=['challenge', 'user'], name='unique_membership')]


class ChallengePost(models.Model):
    """모임 게시글 (모임 멤버만 작성). 작성·수정할 때 AI가 챌린지와 관련 있는지 판단합니다."""
    RELEVANCE_RELATED = 'related'
    RELEVANCE_UNRELATED = 'unrelated'
    RELEVANCE_UNKNOWN = 'unknown'
    RELEVANCE_CHOICES = [
        (RELEVANCE_RELATED, '관련도 높음'),
        (RELEVANCE_UNRELATED, '관련도 낮음'),
        (RELEVANCE_UNKNOWN, '확인하지 못함'),
    ]

    challenge = models.ForeignKey(Challenge, on_delete=models.CASCADE, related_name='posts')
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='challenge_posts')
    title = models.CharField(max_length=100)
    content = models.TextField()
    relevance = models.CharField(max_length=10, choices=RELEVANCE_CHOICES, default=RELEVANCE_UNKNOWN)
    relevance_reason = models.CharField(max_length=300, blank=True)
    # 비공개 메모: 작성자만 보고, 댓글·좋아요·AI 판단·RAG 검색에서 빠짐. 쓸 때 정하면 바꿀 수 없음
    is_private = models.BooleanField(default=False)
    like_users = models.ManyToManyField(settings.AUTH_USER_MODEL, related_name='liked_challenge_posts', blank=True)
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


class ChallengeLog(models.Model):
    """참여자의 하루 실천 기록 (챌린지·사용자·날짜당 한 건)

    값의 뜻은 챌린지 규칙·목표에 따라 다릅니다: 결제 1건 최고가(원) / 그날 결제 횟수 / 그날 지출 합계(원).
    성공 여부는 기준(하루·일주일·기간 전체)에 따라 앞날 기록도 함께 봐야 해서 logs.judge 가 정합니다.
    모임을 나가도 기록은 남도록 멤버십과 묶지 않습니다.
    """
    challenge = models.ForeignKey(Challenge, on_delete=models.CASCADE, related_name='logs')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='challenge_logs')
    date = models.DateField()
    value = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('date',)
        constraints = [models.UniqueConstraint(fields=['challenge', 'user', 'date'], name='unique_challenge_log')]


class ChallengePostImage(models.Model):
    """게시글 사진 (12/22): 글 하나에 common/limits.MAX_POST_IMAGES 장까지

    challenges/post_images.py 가 긴 쪽 1280px JPEG로 다시 저장한 파일만 들어옴 (EXIF·촬영 위치 없음).
    """
    post = models.ForeignKey(ChallengePost, on_delete=models.CASCADE, related_name='images')
    image = models.ImageField(upload_to='challenge_posts/')
    order = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('order', 'id')


@receiver(post_delete, sender=ChallengePostImage)
def delete_post_image_file(sender, instance, **kwargs):
    """사진을 지우면(글 삭제·탈퇴로 함께 지워질 때도) 파일도 지움. 되돌려진 삭제면 파일을 남기도록 커밋 뒤에"""
    name = instance.image.name
    if name:
        storage = instance.image.storage
        transaction.on_commit(lambda: storage.delete(name))
