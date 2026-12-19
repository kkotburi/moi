from datetime import timedelta

from django.conf import settings
from django.db.models import Count, Exists, F, OuterRef, Q
from django.utils import timezone

from common.ai import AIUnavailable, call_ai
from ledger.services import summarize

from .models import Challenge, ChallengePost, Membership

RECENT_DAYS = 30
ACTIVE = Q(memberships__left_at__isnull=True)  # 모임을 나가지 않은 멤버만


def active_memberships(challenge):
    return challenge.memberships.filter(left_at__isnull=True)


def is_active_member(challenge, user):
    return bool(user and user.is_authenticated) and active_memberships(challenge).filter(user=user).exists()


def active_member_exists(user):
    """queryset 에서 쓰는 '이 사용자가 활동 중인 멤버인가' 조건"""
    return Exists(Membership.objects.filter(challenge=OuterRef('pk'), user=user, left_at__isnull=True))


def active_member_count():
    return Count('memberships', filter=ACTIVE, distinct=True)


def public_post_count():
    """비공개 메모는 글 수에 넣지 않음"""
    return Count('posts', filter=Q(posts__is_private=False), distinct=True)


def judge_relevance(challenge, title, content):
    """모임 글이 챌린지와 관련 있는지 AI가 판단합니다. → (relevance, reason)

    AI 서버를 쓸 수 없으면 '판단 보류'로 저장하고 글은 그대로 올립니다.
    """
    payload = {
        'challenge': {
            'title': challenge.title,
            'category': challenge.category.name if challenge.category else '전체',
            'what': challenge.what,
            'target_amount': challenge.target_amount,
            'target_text': challenge.target_text,
            'description': challenge.description,
        },
        'post': {'title': title, 'content': content},
    }
    try:
        result = call_ai('/relevance', payload)
    except AIUnavailable:
        return ChallengePost.RELEVANCE_UNKNOWN, 'AI 서버에 연결하지 못해 판단을 보류했어요.'
    if not isinstance(result, dict):  # 응답이 JSON 객체가 아니면 형식 오류로 보고 판단 보류
        return ChallengePost.RELEVANCE_UNKNOWN, 'AI 응답 형식이 올바르지 않아 판단을 보류했어요.'
    related = result.get('related')
    reason = str(result.get('reason', ''))[:300]
    if related is True:
        return ChallengePost.RELEVANCE_RELATED, reason
    if related is False:
        return ChallengePost.RELEVANCE_UNRELATED, reason
    return ChallengePost.RELEVANCE_UNKNOWN, reason or 'AI가 판단하지 못했어요.'


def hand_over_challenges(user):
    """탈퇴하는 사용자가 만든 챌린지는 가장 먼저 들어온 다른 멤버에게 방장을 넘깁니다.

    다른 멤버가 없는 챌린지만 사용자와 함께 지워집니다. → 넘긴 챌린지 수
    """
    handed = 0
    for challenge in Challenge.objects.filter(creator=user):
        heir = (Membership.objects.filter(challenge=challenge, left_at__isnull=True).exclude(user=user)
                .order_by('joined_at', 'id').select_related('user').first())
        if heir:
            challenge.creator = heir.user
            challenge.save(update_fields=['creator', 'updated_at'])
            handed += 1
    return handed


def should_block(relevance):
    return settings.CHALLENGE_POST_BLOCK_UNRELATED and relevance == ChallengePost.RELEVANCE_UNRELATED


def only_joinable(qs):
    """지금 참여할 수 있는 챌린지만: 함께하기 + 모집 중 + 끝나지 않음 + 정원이 남음

    qs 에 member_count 주석(with_counts 등, 활동 중인 멤버 수)이 있어야 합니다.
    """
    return qs.filter(is_solo=False, is_recruiting=True, end_on__gte=timezone.localdate()).filter(
        Q(max_members__isnull=True) | Q(max_members__gt=F('member_count'))
    )


def joinable_challenges():
    return only_joinable(Challenge.objects.annotate(member_count=active_member_count()))


def recommend(user, limit=3):
    """챌린지 추천 (기본 버전)

    최근 30일 가계부에서 많이 쓴 카테고리의 모집 중 챌린지를 멤버 수 순으로 고르고,
    모자라면 인기 챌린지로 채웁니다.
    TODO: MBTI·챗봇·AI 추천은 이후 단계에서 이 함수에 더합니다.
    """
    today = timezone.localdate()
    summary = summarize(user, today - timedelta(days=RECENT_DAYS - 1), today)
    top_categories = [row for row in summary['by_category'][:3]]

    base = (
        with_user_flags(joinable_challenges().exclude(active_member_exists(user)), user)
        .annotate(like_count=Count('like_users', distinct=True), post_count=public_post_count())
        .select_related('creator', 'category')
    )
    picked, picked_ids = [], set()
    for row in top_categories:
        for challenge in base.filter(category_id=row['category']).order_by('-member_count', '-like_count')[:limit]:
            if challenge.id not in picked_ids and len(picked) < limit:
                picked.append((challenge, f"최근 30일 '{row['name']}'에 {row['amount']:,}원을 썼어요."))
                picked_ids.add(challenge.id)
    if len(picked) < limit:
        for challenge in base.exclude(id__in=picked_ids).order_by('-member_count', '-like_count', '-created_at'):
            picked.append((challenge, '많은 사람이 함께하고 있는 챌린지예요.'))
            if len(picked) >= limit:
                break
    return picked


def with_counts(qs, user=None):
    """목록에서 줄마다 따로 세지 않도록 멤버·좋아요·글 수와 (로그인했으면) 참여·좋아요 여부를 한 번에 붙임"""
    qs = qs.annotate(
        member_count=active_member_count(),
        like_count=Count('like_users', distinct=True),
        post_count=public_post_count(),
    )
    return with_user_flags(qs, user)


def with_user_flags(qs, user):
    if not (user and user.is_authenticated):
        return qs
    return qs.annotate(
        is_member_flag=active_member_exists(user),
        is_liked_flag=Exists(Challenge.like_users.through.objects.filter(challenge=OuterRef('pk'), user=user)),
    )


def search(qs, keyword):
    return qs.filter(Q(title__icontains=keyword) | Q(what__icontains=keyword))
