from django.db import IntegrityError, transaction
from django.db.models import Count
from django.shortcuts import get_object_or_404
from rest_framework import generics, status, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated, IsAuthenticatedOrReadOnly
from rest_framework.response import Response

from common.period import parse_date, parse_period
from common.permissions import IsAuthorOrReadOnly
from common.throttles import AIWriteThrottle

from . import logs as log_rules
from . import rules
from .models import Challenge, ChallengeComment, ChallengeLog, ChallengePost, Membership
from .serializers import (
    ChallengeCommentSerializer, ChallengePostDetailSerializer, ChallengePostSerializer,
    ChallengeLogSerializer, ChallengeSerializer, MembershipSerializer, RulePreviewSerializer,
)
from .services import judge_relevance, only_joinable, recommend, search, should_block, with_counts

ORDERINGS = {
    'latest': ('-created_at',),
    'popular': ('-like_count', '-created_at'),
    'members': ('-member_count', '-created_at'),
    'start': ('start_on', 'id'),
}


class ChallengeViewSet(viewsets.ModelViewSet):
    """챌린지(모임) 목록·생성·상세·수정·삭제

    목록 필터: ?category=1&q=커피&recruiting=true&joined=true&creator=아이디&ordering=popular
    """
    serializer_class = ChallengeSerializer
    permission_classes = [IsAuthenticatedOrReadOnly, IsAuthorOrReadOnly]

    def get_queryset(self):
        qs = with_counts(Challenge.objects.select_related('creator', 'category'), self.request.user)
        if self.action != 'list':
            return qs
        params = self.request.query_params
        if params.get('category'):
            qs = qs.filter(category_id=params['category'])
        if params.get('q'):
            qs = search(qs, params['q'])
        if params.get('recruiting') == 'true':  # 지금 참여할 수 있는 것만 (정원 찬 챌린지 제외)
            qs = only_joinable(qs)
        if params.get('joined') == 'true' and self.request.user.is_authenticated:
            qs = qs.filter(memberships__user=self.request.user)
        if params.get('creator'):
            qs = qs.filter(creator__username=params['creator'])
        return qs.order_by(*ORDERINGS.get(params.get('ordering'), ORDERINGS['latest']))

    def perform_create(self, serializer):
        with transaction.atomic():
            challenge = serializer.save(creator=self.request.user)
            Membership.objects.create(challenge=challenge, user=self.request.user)

    @action(detail=True, methods=['get', 'post', 'delete'], url_path='members',
            permission_classes=[IsAuthenticatedOrReadOnly])
    def members(self, request, pk=None):
        """GET 멤버 목록 / POST 모임 참여 / DELETE 모임 나가기"""
        challenge = self.get_object()
        if request.method == 'GET':
            memberships = challenge.memberships.select_related('user')
            return Response(MembershipSerializer(memberships, many=True).data)

        if request.method == 'POST':
            return self._join(challenge, request.user)

        if not challenge.memberships.filter(user=request.user).exists():
            return Response({'detail': '참여하고 있지 않아요.'}, status=status.HTTP_404_NOT_FOUND)
        if challenge.creator == request.user:
            return Response({'detail': '만든 사람은 나갈 수 없어요. 챌린지를 삭제해 주세요.'},
                            status=status.HTTP_400_BAD_REQUEST)
        challenge.memberships.filter(user=request.user).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    @staticmethod
    def _join(challenge, user):
        """모임 참여. 마지막 자리에 여러 명이 동시에 참여해도 정원을 넘지 않게
        챌린지 행을 잠근 뒤(SQLite 는 IMMEDIATE 트랜잭션으로 쓰기를 한 줄로 세움) 다시 세고 넣습니다."""
        with transaction.atomic():
            challenge = Challenge.objects.select_for_update().get(pk=challenge.pk)
            if challenge.memberships.filter(user=user).exists():
                return Response({'detail': '이미 참여하고 있어요.'}, status=status.HTTP_409_CONFLICT)
            if not challenge.is_recruiting or challenge.status == 'ended':
                return Response({'detail': '모집이 끝난 챌린지예요.'}, status=status.HTTP_400_BAD_REQUEST)
            count = challenge.memberships.count()
            if challenge.max_members and count >= challenge.max_members:
                return Response({'detail': '정원이 다 찼어요.'}, status=status.HTTP_400_BAD_REQUEST)
            try:
                with transaction.atomic():
                    Membership.objects.create(challenge=challenge, user=user)
            except IntegrityError:  # 같은 사람이 버튼을 두 번 누른 경우
                return Response({'detail': '이미 참여하고 있어요.'}, status=status.HTTP_409_CONFLICT)
        return Response({'member_count': count + 1}, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['post', 'delete'], url_path='likes', permission_classes=[IsAuthenticated])
    def likes(self, request, pk=None):
        challenge = self.get_object()
        liked = challenge.like_users.filter(pk=request.user.pk).exists()
        if request.method == 'POST':
            if liked:
                return Response({'detail': '이미 좋아요를 눌렀어요.'}, status=status.HTTP_409_CONFLICT)
            challenge.like_users.add(request.user)
            return Response({'like_count': challenge.like_users.count()}, status=status.HTTP_201_CREATED)
        if not liked:
            return Response({'detail': '좋아요를 누르지 않았어요.'}, status=status.HTTP_404_NOT_FOUND)
        challenge.like_users.remove(request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


class ChallengePostListCreateView(generics.ListCreateAPIView):
    """모임 게시글: 읽기는 누구나, 쓰기는 모임 멤버만. 쓸 때 AI가 챌린지 관련성을 판단합니다."""
    serializer_class = ChallengePostSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    throttle_classes = [AIWriteThrottle]  # 글을 쓸 때마다 AI를 부르므로 하루 횟수 제한

    def get_challenge(self):
        return get_object_or_404(Challenge, pk=self.kwargs['challenge_pk'])

    def get_queryset(self):
        qs = ChallengePost.objects.filter(challenge_id=self.kwargs['challenge_pk'])
        relevance = self.request.query_params.get('relevance')
        if relevance:
            qs = qs.filter(relevance=relevance)
        return qs.select_related('author').annotate(comment_count=Count('comments')).order_by('-created_at')

    def perform_create(self, serializer):
        challenge = self.get_challenge()
        if not challenge.memberships.filter(user=self.request.user).exists():
            raise PermissionDenied('모임에 참여한 사람만 글을 쓸 수 있어요.')
        data = serializer.validated_data
        relevance, reason = judge_relevance(challenge, data['title'], data['content'])
        if should_block(relevance):
            raise ValidationError({'detail': f'챌린지와 관련 없는 글이라 올릴 수 없어요. {reason}'.strip()})
        serializer.save(challenge=challenge, author=self.request.user,
                        relevance=relevance, relevance_reason=reason)


class ChallengePostDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = ChallengePostDetailSerializer
    permission_classes = [IsAuthenticatedOrReadOnly, IsAuthorOrReadOnly]
    throttle_classes = [AIWriteThrottle]
    lookup_url_kwarg = 'post_pk'

    def get_queryset(self):
        return (ChallengePost.objects.filter(challenge_id=self.kwargs['challenge_pk'])
                .select_related('author', 'challenge__category')
                .prefetch_related('comments__author'))

    def perform_update(self, serializer):
        post = serializer.instance
        title = serializer.validated_data.get('title', post.title)
        content = serializer.validated_data.get('content', post.content)
        if (title, content) == (post.title, post.content):
            serializer.save()
            return
        relevance, reason = judge_relevance(post.challenge, title, content)
        if should_block(relevance):
            raise ValidationError({'detail': f'챌린지와 관련 없는 글이라 올릴 수 없어요. {reason}'.strip()})
        serializer.save(relevance=relevance, relevance_reason=reason)


class ChallengeCommentListCreateView(generics.ListCreateAPIView):
    """모임 게시글 댓글: 로그인한 사람은 누구나 (모임 멤버가 아니어도) 쓸 수 있습니다."""
    serializer_class = ChallengeCommentSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    pagination_class = None

    def get_post(self):
        return get_object_or_404(ChallengePost, pk=self.kwargs['post_pk'], challenge_id=self.kwargs['challenge_pk'])

    def get_queryset(self):
        return self.get_post().comments.select_related('author')

    def perform_create(self, serializer):
        serializer.save(post=self.get_post(), author=self.request.user)


class ChallengeCommentDeleteView(generics.DestroyAPIView):
    permission_classes = [IsAuthenticated, IsAuthorOrReadOnly]
    lookup_url_kwarg = 'comment_pk'

    def get_queryset(self):
        return ChallengeComment.objects.filter(
            post_id=self.kwargs['post_pk'], post__challenge_id=self.kwargs['challenge_pk'],
        )


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def recommendations(request):
    """추천 챌린지 ?limit=3"""
    try:
        limit = max(1, min(int(request.query_params.get('limit', 3)), 10))
    except ValueError:
        limit = 3
    picked = recommend(request.user, limit)
    data = []
    for challenge, reason in picked:
        item = ChallengeSerializer(challenge, context={'request': request}).data
        item['reason'] = reason
        data.append(item)
    return Response(data)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def rule_preview(request):
    """챌린지 규칙 시뮬레이션 (저장하지 않음)

    본문: {"category": 4, "start": "2026-11-20", "end": "2026-12-19",
           "rule_type": "max_unit_price", "rule_value": 3000,
           "quick": {"daily_count": "2.0", "unit_price": 5000}}   ← quick 은 간편 입력일 때만
    rule_type·rule_value 를 빼면 기준 데이터와 규칙별 선택 범위만 돌려줍니다.
    """
    form = RulePreviewSerializer(data=request.data)
    form.is_valid(raise_exception=True)
    data = form.validated_data
    start, end = parse_period({'start': data['start'].isoformat(), 'end': data['end'].isoformat()}, required=True)
    category = data['category']
    if data.get('quick'):
        baseline = rules.quick_baseline(category, start, end, data['quick']['daily_count'],
                                        data['quick']['unit_price'])
    else:
        baseline = rules.ledger_baseline(request.user, category, start, end)
    ranges = rules.rule_ranges(baseline)
    result = None
    if data.get('rule_type'):
        rules.check_value(ranges, data['rule_type'], data['rule_value'])
        result = rules.simulate(baseline, data['rule_type'], data['rule_value'])
        if data.get('challenge_days'):
            result['challenge_days'] = data['challenge_days']
            result['challenge_saving'] = rules.challenge_saving(result, baseline['days'], data['challenge_days'])
    return Response({
        'category': {'id': category.id, 'code': category.code, 'name': category.name},
        'start': start.isoformat(), 'end': end.isoformat(), 'days': baseline['days'],
        'baseline': rules.describe_baseline(baseline),
        'ranges': ranges,
        'result': result,
        'comparison': rules.comparison(request.user, baseline),
    })


# ------------------------------------------------------------------ 일일 기록 (성공 캘린더)
def _logbook(request, challenge_pk):
    """규칙이 있는 챌린지와 요청한 사람의 멤버십. 멤버가 아니면 403"""
    challenge = get_object_or_404(Challenge.objects.select_related('category'), pk=challenge_pk)
    if not challenge.rule_type:
        raise NotFound('이 챌린지에는 일일 기록이 없어요.')
    membership = challenge.memberships.filter(user=request.user).first()
    if membership is None:
        raise PermissionDenied('모임에 참여한 사람만 기록할 수 있어요.')
    return challenge, membership


def _record(log, challenge):
    return {'date': log.date.isoformat(), 'value': log.value, 'success': log.value <= challenge.rule_value}


def _rule(challenge):
    return {
        'type': challenge.rule_type, 'value': challenge.rule_value,
        'text': rules.rule_text(challenge.category.name, challenge.rule_type, challenge.rule_value),
        'value_label': rules.LOG_VALUE_LABELS[challenge.rule_type],
        'value_max': rules.LOG_VALUE_MAX[challenge.rule_type],
    }


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def challenge_logs(request, challenge_pk):
    """내 일일 기록과 달성 현황. ?month=YYYY-MM 이면 그 달 기록만 (달성 현황은 항상 전체 기간)"""
    challenge, membership = _logbook(request, challenge_pk)
    records = log_rules.user_logs(challenge, request.user)
    shown = records
    month = request.query_params.get('month')
    if month:
        first = parse_date(f'{month}-01', 'month')
        shown = [log for log in records if (log.date.year, log.date.month) == (first.year, first.month)]
    return Response({
        'rule': _rule(challenge),
        'records': [_record(log, challenge) for log in shown],
        'summary': log_rules.summary(challenge, membership, records),
    })


@api_view(['PUT', 'DELETE'])
@permission_classes([IsAuthenticated])
def challenge_log_detail(request, challenge_pk, day):
    """PUT 하루 기록 추가·수정 {"value": 3000} / DELETE 기록 지우기 (미기록으로 돌아감)"""
    challenge, membership = _logbook(request, challenge_pk)
    date = parse_date(day, 'date')
    log_rules.check_date(challenge, membership, date)
    log = ChallengeLog.objects.filter(challenge=challenge, user=request.user, date=date).first()

    if request.method == 'DELETE':
        if log is None:
            return Response({'detail': '이 날짜에는 기록이 없어요.'}, status=status.HTTP_404_NOT_FOUND)
        log.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    form = ChallengeLogSerializer(data=request.data)
    form.is_valid(raise_exception=True)
    value = form.validated_data['value']
    if value > rules.LOG_VALUE_MAX[challenge.rule_type]:
        raise ValidationError({'value': f"{rules.LOG_VALUE_MAX[challenge.rule_type]:,} 이하로 입력해 주세요."})
    created = log is None
    if created:
        try:
            with transaction.atomic():
                log = ChallengeLog.objects.create(challenge=challenge, user=request.user, date=date, value=value)
        except IntegrityError:  # 같은 날을 동시에 두 번 저장한 경우
            log = ChallengeLog.objects.get(challenge=challenge, user=request.user, date=date)
            created = False
    if not created:
        log.value = value
        log.save(update_fields=['value', 'updated_at'])
    body = _record(log, challenge)
    body['summary'] = log_rules.summary(challenge, membership, log_rules.user_logs(challenge, request.user))
    return Response(body, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)
