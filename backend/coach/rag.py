"""RAG: 커뮤니티 글·챌린지 모임 글을 뜻으로 검색합니다.

1. 글마다 임베딩(숫자 벡터)을 만들어 Embedding 테이블에 저장 (글이 바뀌면 다시 만듦)
2. 질문도 벡터로 바꿔 코사인 유사도가 높은 글을 고름
3. 고른 글을 Agent 가 답의 근거로 씀

벡터 DB 없이 파이썬으로 계산합니다. 글이 수천 개 정도면 충분히 빠르고,
더 많아지면 pgvector 나 FAISS 로 바꾸면 됩니다 (search 함수만 교체).
"""
import hashlib
import math
from array import array

from challenges.models import ChallengePost
from common.ai import call_ai
from community.models import Post

from .models import Embedding

EMBED_BATCH = 100
MAX_NEW_PER_SEARCH = 300  # 한 번 검색할 때 새로 만들 최대 개수 (첫 검색이 너무 느려지지 않게)
MIN_SCORE = 0.33        # 이보다 낮으면 뜻이 멀다고 봄 (text-embedding-3-small 기준으로 맞춘 값)
RELATIVE_WINDOW = 0.15  # 1등과 이만큼 이상 차이 나는 글은 뺌 (관련 약한 글이 끼지 않게)
SNIPPET = 160


def _documents():
    """검색 대상 글. 관련 없음으로 판단된 모임 글과 비공개 메모는 뺍니다."""
    docs = {}
    for post in Post.objects.only('id', 'title', 'content'):
        docs[(Embedding.SOURCE_POST, post.id)] = {
            'text': f'{post.title}\n{post.content}',
            'title': post.title, 'content': post.content,
            'where': '커뮤니티', 'link': f'/community/{post.id}',
        }
    posts = (ChallengePost.objects.exclude(relevance=ChallengePost.RELEVANCE_UNRELATED).filter(is_private=False)
             .select_related('challenge').only('id', 'title', 'content', 'challenge__id', 'challenge__title'))
    for post in posts:
        docs[(Embedding.SOURCE_CHALLENGE_POST, post.id)] = {
            'text': f'[{post.challenge.title}] {post.title}\n{post.content}',
            'title': post.title, 'content': post.content,
            'where': f"챌린지 '{post.challenge.title}'",
            'link': f'/challenges/{post.challenge.id}/posts/{post.id}',
        }
    return docs


def _hash(text):
    return hashlib.sha1(text[:2000].encode('utf-8')).hexdigest()


def _pack(vector):
    norm = math.sqrt(sum(v * v for v in vector)) or 1.0
    return array('f', (v / norm for v in vector)).tobytes()


def _unpack(blob):
    values = array('f')
    values.frombytes(bytes(blob))
    return values


def embed_texts(texts, usage=None):
    result = call_ai('/embed', {'texts': texts})
    if usage is not None:
        usage['embed_tokens'] = usage.get('embed_tokens', 0) + int(result.get('usage', {}).get('total_tokens', 0))
    return result['model'], result['vectors']


def ensure_index(model, docs=None, limit=MAX_NEW_PER_SEARCH, usage=None):
    """빠졌거나 바뀐 글의 벡터를 만들고, 지워진 글의 벡터는 지웁니다. 새로 만든 개수를 돌려줍니다."""
    docs = _documents() if docs is None else docs
    stored = {(e.source_type, e.source_id): e for e in Embedding.objects.defer('vector')}
    gone = [e.id for key, e in stored.items() if key not in docs]
    if gone:
        Embedding.objects.filter(id__in=gone).delete()

    todo = []
    for key, doc in docs.items():
        current = stored.get(key)
        digest = _hash(doc['text'])
        if current is None or current.content_hash != digest or current.model != model:
            todo.append((key, doc['text'], digest))
    todo = todo[:limit]
    for i in range(0, len(todo), EMBED_BATCH):
        batch = todo[i:i + EMBED_BATCH]
        used_model, vectors = embed_texts([text for _, text, _ in batch], usage)
        for ((source_type, source_id), _, digest), vector in zip(batch, vectors):
            Embedding.objects.update_or_create(
                source_type=source_type, source_id=source_id,
                defaults={'content_hash': digest, 'model': used_model, 'vector': _pack(vector)},
            )
    return len(todo)


def search(query, limit=3, usage=None):
    """질문과 뜻이 가까운 글을 점수 순으로 돌려줍니다."""
    model, (query_vector,) = embed_texts([query], usage)
    docs = _documents()
    ensure_index(model, docs, usage=usage)
    q = _unpack(_pack(query_vector))
    scored = []
    for e in Embedding.objects.filter(model=model):
        doc = docs.get((e.source_type, e.source_id))
        if doc is None:
            continue
        score = sum(a * b for a, b in zip(q, _unpack(e.vector)))
        if score >= MIN_SCORE:
            scored.append((score, doc))
    scored.sort(key=lambda item: item[0], reverse=True)
    if scored:
        cutoff = scored[0][0] - RELATIVE_WINDOW
        scored = [item for item in scored if item[0] >= cutoff]
    return [
        {'title': doc['title'], 'snippet': doc['content'][:SNIPPET], 'where': doc['where'],
         'link': doc['link'], 'score': round(score, 3)}
        for score, doc in scored[:limit]
    ]
