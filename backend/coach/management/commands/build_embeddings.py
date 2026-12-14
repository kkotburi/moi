from django.core.management.base import BaseCommand, CommandError

from common.ai import AIUnavailable
from coach import rag


class Command(BaseCommand):
    help = 'RAG 검색용 글 벡터를 미리 만듭니다 (안 해도 첫 검색 때 자동으로 만듦)'

    def handle(self, *args, **options):
        try:
            model, _ = rag.embed_texts(['모이'])
            usage = {}
            total = 0
            while True:
                made = rag.ensure_index(model, usage=usage)
                total += made
                if made < rag.MAX_NEW_PER_SEARCH:
                    break
        except AIUnavailable as exc:
            raise CommandError(f'AI 서버에 연결할 수 없어요: {exc}')
        self.stdout.write(self.style.SUCCESS(
            f"벡터 {total}개를 새로 만들었어요. (모델 {model}, 임베딩 토큰 {usage.get('embed_tokens', 0):,})"))
