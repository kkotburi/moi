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
