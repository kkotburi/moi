from django.conf import settings
from django.db import models


class Embedding(models.Model):
    """RAG 검색용 글 벡터. 원본 글이 바뀌면 content_hash 가 달라져 다시 만듭니다."""
    SOURCE_POST = 'post'
    SOURCE_CHALLENGE_POST = 'challenge_post'
    SOURCE_CHOICES = [(SOURCE_POST, '커뮤니티 글'), (SOURCE_CHALLENGE_POST, '챌린지 모임 글')]

    source_type = models.CharField(max_length=20, choices=SOURCE_CHOICES)
    source_id = models.PositiveIntegerField()
    content_hash = models.CharField(max_length=40)
    model = models.CharField(max_length=50)
    vector = models.BinaryField(help_text='float32 배열, 길이 1로 정규화')
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['source_type', 'source_id'], name='unique_embedding_source')]

    def __str__(self):
        return f'{self.source_type}:{self.source_id}'


class AgentRun(models.Model):
    """AI Agent 실행 기록 (본인만 조회). 입력·Tool 호출 단계·출력·토큰 사용량·상태를 남깁니다."""
    KIND_CHAT = 'chat'
    KIND_CHALLENGE = 'challenge_recommendation'
    KIND_CHOICES = [(KIND_CHAT, '소비 코치 대화'), (KIND_CHALLENGE, '챌린지 추천')]
    STATUS_OK = 'ok'
    STATUS_FALLBACK = 'fallback'        # AI 실패·형식 오류 → 규칙 기반 결과
    STATUS_INSUFFICIENT = 'insufficient'  # 기록이 적어 AI 를 부르지 않음
    STATUS_ERROR = 'error'
    STATUS_CHOICES = [(STATUS_OK, '성공'), (STATUS_FALLBACK, 'AI 실패 대체'),
                      (STATUS_INSUFFICIENT, '기록 부족'), (STATUS_ERROR, '오류')]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='agent_runs')
    kind = models.CharField(max_length=30, choices=KIND_CHOICES)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES)
    input = models.JSONField(default=dict)
    steps = models.JSONField(default=list)
    output = models.JSONField(default=dict)
    usage = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('-created_at', '-id')

    def __str__(self):
        return f'{self.user_id}:{self.kind}:{self.status}'
