from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.db.models import Count, Exists, OuterRef, Q
from django.utils import timezone
from django.shortcuts import get_object_or_404
from rest_framework import generics, status, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated, IsAuthenticatedOrReadOnly
from rest_framework.response import Response

from common.params import int_param
from common.period import parse_date, parse_period
from common.permissions import IsAuthorOrReadOnly
from common.throttles import AIWriteThrottle

from . import logs as log_rules
from . import post_images
from . import rules
from .models import Challenge, ChallengeComment, ChallengeLog, ChallengePost, Membership
from .serializers import (
    AuthoredPostSerializer, ChallengeCommentSerializer, ChallengePostDetailSerializer, ChallengePostSerializer,
    ChallengeLogSerializer, ChallengeSerializer, MembershipSerializer, RulePreviewSerializer,
    SimulationInputSerializer, count_goal_text,
)
from .services import (
    active_member_exists, active_memberships, is_active_member, judge_relevance, only_joinable, recommend, search,
    should_block, with_counts,
)

ORDERINGS = {
    'latest': ('-created_at',),
    'popular': ('-like_count', '-created_at'),
    'members': ('-member_count', '-created_at'),
    'start': ('start_on', 'id'),
}

User = get_user_model()


class ChallengeViewSet(viewsets.ModelViewSet):
    """챌린지(모임) 목록·생성·상세·수정·삭제

    목록 필터: ?category=1&q=커피&recruiting=true&joined=true&creator=아이디&member=아이디&liked=true&ordering=popular
    (member: 그 사람이 활동 중인 챌린지, liked: 내가 하트 누른 챌린지 — 프로필 화면)
    """
    serializer_class = ChallengeSerializer
    permission_classes = [IsAuthenticatedOrReadOnly, IsAuthorOrReadOnly]

    def get_queryset(self):
        qs = with_counts(Challenge.objects.select_related('creator', 'category'), self.request.user)
        user = self.request.user
        # 혼자 하기 챌린지는 목록·상세 모두 만든 사람에게만 보임
        qs = qs.filter(Q(is_solo=False) | Q(creator=user)) if user.is_authenticated else qs.filter(is_solo=False)
        if self.action != 'list':
            return qs
        params = self.request.query_params
        category = int_param(params, 'category')
        if category is not None:
            qs = qs.filter(category_id=category)
        if params.get('q'):
            qs = search(qs, params['q'])
        if params.get('recruiting') == 'true':  # 지금 참여할 수 있는 것만 (정원 찬 챌린지 제외)
            qs = only_joinable(qs)
        if params.get('joined') == 'true' and user.is_authenticated:
            qs = qs.filter(active_member_exists(user))
        if params.get('creator'):
            qs = qs.filter(creator__username=params['creator'])
        if params.get('member'):  # 남의 혼자 하기 챌린지는 위에서 이미 빠짐
            person = User.objects.filter(username=params['member']).first()
            qs = qs.filter(active_member_exists(person)) if person else qs.none()
        if params.get('liked') == 'true':  # 좋아요 목록은 본인 것만 (남의 좋아요는 공개하지 않음)
            qs = qs.filter(like_users=user) if user.is_authenticated else qs.none()
        return qs.order_by(*ORDERINGS.get(params.get('ordering'), ORDERINGS['latest']))

    def perform_create(self, serializer):
        with transaction.atomic():
            challenge = serializer.save(creator=self.request.user)
            Membership.objects.create(challenge=challenge, user=self.request.user)

    @action(detail=True, methods=['get', 'post', 'delete'], url_path='members',
            permission_classes=[IsAuthenticatedOrReadOnly])
    def members(self, request, pk=None):
        """GET 활동 중인 멤버 목록 / POST 모임 참여 / DELETE 모임 나가기

        나가도 멤버십을 지우지 않고 left_at 만 남깁니다 (기록·글 보존). 다시 참여하면 같은 행을 되살립니다.
        """
        challenge = self.get_object()
        if request.method == 'GET':
            memberships = active_memberships(challenge).select_related('user')
            return Response(MembershipSerializer(memberships, many=True).data)

        if request.method == 'POST':
            return self._join(challenge, request.user)

        membership = active_memberships(challenge).filter(user=request.user).first()
        if membership is None:
            return Response({'detail': '참여하고 있지 않아요.'}, status=status.HTTP_404_NOT_FOUND)
        if challenge.creator == request.user:
            return Response({'detail': '만든 사람은 나갈 수 없어요. 챌린지를 삭제해 주세요.'},
                            status=status.HTTP_400_BAD_REQUEST)
        membership.left_at = timezone.now()
        membership.save(update_fields=['left_at'])
        return Response(status=status.HTTP_204_NO_CONTENT)

    @staticmethod
    def _join(challenge, user):
        """모임 참여. 마지막 자리에 여러 명이 동시에 참여해도 정원을 넘지 않게
        챌린지 행을 잠근 뒤(SQLite 는 IMMEDIATE 트랜잭션으로 쓰기를 한 줄로 세움) 다시 세고 넣습니다."""
        with transaction.atomic():
            challenge = Challenge.objects.select_for_update().get(pk=challenge.pk)
            previous = challenge.memberships.filter(user=user).first()
            if previous and previous.left_at is None:
                return Response({'detail': '이미 참여하고 있어요.'}, status=status.HTTP_409_CONFLICT)
            if challenge.is_solo:
                return Response({'detail': '혼자 하는 챌린지라 참여할 수 없어요.'}, status=status.HTTP_400_BAD_REQUEST)
            if not challenge.is_recruiting or challenge.status == 'ended':
                return Response({'detail': '모집이 끝난 챌린지예요.'}, status=status.HTTP_400_BAD_REQUEST)
            count = active_memberships(challenge).count()
            if challenge.max_members and count >= challenge.max_members:
                return Response({'detail': '정원이 다 찼어요.'}, status=status.HTTP_400_BAD_REQUEST)
            if previous:  # 나갔다가 다시 참여: 같은 행을 되살리고 참여 시각을 새로 씀
                previous.left_at = None
                previous.joined_at = timezone.now()
                previous.save(update_fields=['left_at', 'joined_at'])
            else:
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


PRIVATE_REASON = '비공개 메모는 AI 판단을 하지 않아요.'


def visible_posts(request, challenge_pk):
    """보이는 모임 글: 공개 글 + 내가 쓴 비공개 메모

    혼자 하기 챌린지의 게시판 글은 혼자 하는 동안 만든 사람만 봅니다. 함께하기(모집)로 바꾸면 공개됩니다.
    """
    qs = ChallengePost.objects.filter(challenge_id=challenge_pk)
    user = request.user
    if not user.is_authenticated:
        return qs.filter(is_private=False, challenge__is_solo=False)
    shared = Q(is_private=False) & (Q(challenge__is_solo=False) | Q(challenge__creator=user))
    return qs.filter(shared | Q(author=user)).annotate(
        is_liked_flag=Exists(ChallengePost.like_users.through.objects.filter(
            challengepost=OuterRef('pk'), user=user)))


class ChallengePostListCreateView(generics.ListCreateAPIView):
    """모임 게시글: 공개 글은 누구나 읽고, 비공개 메모는 쓴 사람만 봅니다. 쓰기는 활동 중인 멤버만.

    공개 글은 쓸 때 AI가 챌린지 관련성을 판단합니다. 혼자 하기 챌린지도 같은 게시판을 쓰고 (12/19 회의),
    그 글은 혼자 하는 동안 만든 사람만 봅니다 (visible_posts).
    """
    serializer_class = ChallengePostSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    throttle_classes = [AIWriteThrottle]  # 글을 쓸 때마다 AI를 부르므로 하루 횟수 제한

    def get_challenge(self):
        return get_object_or_404(Challenge, pk=self.kwargs['challenge_pk'])

    def get_queryset(self):
        qs = visible_posts(self.request, self.kwargs['challenge_pk'])
        relevance = self.request.query_params.get('relevance')
        if relevance:
            qs = qs.filter(relevance=relevance)
        if self.request.query_params.get('private') in ('true', 'false'):
            qs = qs.filter(is_private=self.request.query_params['private'] == 'true')
        return qs.select_related('author').prefetch_related('images').annotate(
            comment_count=Count('comments', distinct=True), like_count=Count('like_users', distinct=True),
        ).order_by('-created_at')

    def perform_create(self, serializer):
        """사진은 multipart 의 images (여러 개). AI 를 부르기 전에 사진부터 확인해서 문제가 있으면 바로 400"""
        challenge = self.get_challenge()
        if not is_active_member(challenge, self.request.user):
            raise PermissionDenied('모임에 참여한 사람만 글을 쓸 수 있어요.')
        photos = post_images.prepare(self.request.FILES.getlist('images'))
        data = serializer.validated_data
        if data.get('is_private', False):
            extra = {'is_private': True, 'relevance': ChallengePost.RELEVANCE_UNKNOWN, 'relevance_reason': PRIVATE_REASON}
        else:
            relevance, reason = judge_relevance(challenge, data['title'], data['content'])
            if should_block(relevance):
                raise ValidationError({'detail': f'챌린지와 관련 없는 글이라 올릴 수 없어요. {reason}'.strip()})
            extra = {'relevance': relevance, 'relevance_reason': reason}
        with transaction.atomic():
            post = serializer.save(challenge=challenge, author=self.request.user, **extra)
            post_images.save(post, photos)


class ChallengePostDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = ChallengePostDetailSerializer
    permission_classes = [IsAuthenticatedOrReadOnly, IsAuthorOrReadOnly]
    throttle_classes = [AIWriteThrottle]
    lookup_url_kwarg = 'post_pk'

    def get_queryset(self):
        return (visible_posts(self.request, self.kwargs['challenge_pk'])
                .select_related('author', 'challenge__category')
                .prefetch_related('comments__author', 'images'))

    def perform_update(self, serializer):
        """사진: multipart 의 images 는 뒤에 더하고, remove_images (사진 id 목록) 는 지움. 둘 다 없으면 사진은 그대로"""
        post = serializer.instance
        data = self.request.data
        raw_remove = data.getlist('remove_images') if hasattr(data, 'getlist') else data.get('remove_images') or []
        removing = post_images.ids_to_remove(post, raw_remove)
        photos = post_images.prepare(self.request.FILES.getlist('images'), current=post.images.count() - len(removing))
        title = serializer.validated_data.get('title', post.title)
        content = serializer.validated_data.get('content', post.content)
        extra = {}
        if not post.is_private and (title, content) != (post.title, post.content):
            relevance, reason = judge_relevance(post.challenge, title, content)
            if should_block(relevance):
                raise ValidationError({'detail': f'챌린지와 관련 없는 글이라 올릴 수 없어요. {reason}'.strip()})
            extra = {'relevance': relevance, 'relevance_reason': reason}
        with transaction.atomic():
            post = serializer.save(**extra)
            removing.delete()  # 파일은 커밋 뒤 지움 (models.delete_post_image_file)
            post_images.save(post, photos)
        # 응답의 사진 목록은 DRF 가 미리 불러 둔 목록(prefetch)을 비워서 새로 읽음 (UpdateModelMixin.update)


class AuthoredPostListView(generics.ListAPIView):
    """한 사람이 쓴 모임 글 (프로필의 '작성한 글'): ?author=아이디

    공개 글만 보여 주고 (혼자 하기 챌린지의 글은 빼고), 내 프로필이면 비공개 메모·혼자 하기 글도 함께 보여 줍니다.
    """
    serializer_class = AuthoredPostSerializer

    def get_queryset(self):
        username = self.request.query_params.get('author')
        if not username:
            raise ValidationError({'author': '누가 쓴 글인지 아이디를 보내 주세요.'})
        qs = ChallengePost.objects.filter(author__username=username)
        user = self.request.user
        if not (user.is_authenticated and user.username == username):
            qs = qs.filter(is_private=False, challenge__is_solo=False)
        return qs.select_related('challenge').annotate(
            comment_count=Count('comments', distinct=True), like_count=Count('like_users', distinct=True),
        ).order_by('-created_at')


class ChallengeCommentListCreateView(generics.ListCreateAPIView):
    """모임 게시글 댓글: 로그인한 사람은 누구나 (모임 멤버가 아니어도) 쓸 수 있습니다."""
    serializer_class = ChallengeCommentSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    pagination_class = None

    def get_post(self):
        return get_object_or_404(visible_posts(self.request, self.kwargs['challenge_pk']), pk=self.kwargs['post_pk'])

    def get_queryset(self):
        return self.get_post().comments.select_related('author')

    def perform_create(self, serializer):
        post = self.get_post()
        if post.is_private:
            raise ValidationError({'detail': '비공개 메모에는 댓글을 달 수 없어요.'})
        serializer.save(post=post, author=self.request.user)


@api_view(['POST', 'DELETE'])
@permission_classes([IsAuthenticated])
def challenge_post_likes(request, challenge_pk, post_pk):
    """모임 글 좋아요 POST(201, 중복 409) / 취소 DELETE(204, 누르지 않았으면 404). 비공개 메모는 안 됨"""
    post = get_object_or_404(visible_posts(request, challenge_pk), pk=post_pk)
    if post.is_private:
        return Response({'detail': '비공개 메모에는 좋아요를 누를 수 없어요.'}, status=status.HTTP_400_BAD_REQUEST)
    liked = post.like_users.filter(pk=request.user.pk).exists()
    if request.method == 'POST':
        if liked:
            return Response({'detail': '이미 좋아요를 눌렀어요.'}, status=status.HTTP_409_CONFLICT)
        post.like_users.add(request.user)
        return Response({'like_count': post.like_users.count()}, status=status.HTTP_201_CREATED)
    if not liked:
        return Response({'detail': '좋아요를 누르지 않았어요.'}, status=status.HTTP_404_NOT_FOUND)
    post.like_users.remove(request.user)
    return Response(status=status.HTTP_204_NO_CONTENT)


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


def _simulation_baseline(request, data):
    """검사를 마친 시뮬레이션 입력 → (시작일, 종료일, 기준 데이터)"""
    start, end = parse_period({'start': data['start'].isoformat(), 'end': data['end'].isoformat()}, required=True)
    if data.get('quick'):
        quick = data['quick']
        return start, end, rules.quick_baseline(
            data['categories'][0], start, end, quick['daily_count'], quick['unit_price'])
    return start, end, rules.ledger_baseline(request.user, data['categories'], start, end)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def rule_preview(request):
    """챌린지 규칙 시뮬레이션 (저장하지 않음)

    본문: {"category": 4, "start": "2026-11-20", "end": "2026-12-19",
           "rule_type": "max_unit_price", "rule_value": 3000,
           "quick": {"daily_count": "2.0", "unit_price": 5000}}   ← quick 은 간편 입력일 때만
    여러 카테고리를 합쳐 계산하려면 category 대신 "categories": [2, 3, 4] (간편 입력과 함께 쓸 수 없음)
    줄인 결제의 대체 비용은 "substitute_options": {"mode": "custom", "unit_cost": 1000} 로 바꿈
    (mode: default·custom·none, 없으면 default. custom 은 카테고리가 하나일 때만)
    rule_type·rule_value 를 빼면 기준 데이터와 규칙별 선택 범위만 돌려줍니다.
    """
    form = RulePreviewSerializer(data=request.data)
    form.is_valid(raise_exception=True)
    data = form.validated_data
    start, end, baseline = _simulation_baseline(request, data)
    categories = data['categories']
    ranges = rules.rule_ranges(baseline, request.user)
    result = None
    if data.get('rule_type'):
        rules.check_value(ranges, data['rule_type'], data['rule_value'])
        result = rules.simulate(baseline, data['rule_type'], data['rule_value'], data.get('substitute_options'))
        if data.get('challenge_days'):
            result['challenge_days'] = data['challenge_days']
            result['challenge_saving'] = rules.challenge_saving(result, baseline['days'], data['challenge_days'])
    picked = [{'id': c.id, 'code': c.code, 'name': c.name} for c in categories]
    return Response({
        'category': picked[0] if len(picked) == 1 else None,  # 여러 개면 null
        'categories': picked, 'category_label': rules.categories_label(categories),
        'start': start.isoformat(), 'end': end.isoformat(), 'days': baseline['days'],
        **rules.describe_period(baseline),
        'baseline': rules.describe_baseline(baseline),
        'data_quality': rules.data_quality(baseline),  # 간편 입력이면 null
        'chart': None if result else rules.spending_chart(baseline),  # 목표를 바꿀 때마다 다시 보내지 않음
        'substitute_defaults': rules.substitute_defaults(categories),
        'ranges': ranges,
        'result': result,
        'comparison': rules.comparison(request.user, baseline),
    })


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def rule_compare(request):
    """절약 방법 비교 (저장하지 않음). 본문은 rule_preview 에서 rule_type·rule_value·challenge_days 를 뺀 것

    같은 기준 데이터로 방법을 최대 4개 계산합니다. candidates 의 항목은 rule_preview 의 result 와 같은 모양입니다.
    """
    form = SimulationInputSerializer(data=request.data)
    form.is_valid(raise_exception=True)
    _start, _end, baseline = _simulation_baseline(request, form.validated_data)
    return Response({
        'days': baseline['days'],
        'candidates': rules.compare_rules(baseline, request.user, form.validated_data.get('substitute_options')),
    })


# ------------------------------------------------------------------ 일일 기록 (성공 캘린더)
def _logbook(request, challenge_pk, write=False):
    """규칙이나 목표가 있는 챌린지와 요청한 사람의 멤버십. 멤버가 아니면 403, 나간 멤버는 보기만 가능"""
    challenge = get_object_or_404(Challenge.objects.select_related('category'), pk=challenge_pk)
    if not challenge.has_calendar:
        raise NotFound('이 챌린지에는 일일 기록이 없어요.')
    membership = challenge.memberships.filter(user=request.user).first()
    if membership is None:
        raise PermissionDenied('모임에 참여한 사람만 기록할 수 있어요.')
    if write and membership.left_at:
        raise PermissionDenied('모임을 나가서 새로 기록할 수 없어요.')
    return challenge, membership


def _record(log, results):
    return {'date': log.date.isoformat(), 'value': log.value, 'success': results[log.date]}


def _rule(challenge):
    """캘린더에 보여 줄 목표. span 이 day 가 아니면 묶음(일주일·기간 전체) 안에서 더해서 판정"""
    goal = log_rules.goal(challenge)
    name = challenge.category.name if challenge.category else '전체'
    if challenge.rule_type:
        text = rules.rule_text(name, challenge.rule_type, challenge.rule_value)
    elif challenge.target_count is not None:
        text = f'{name} {count_goal_text(challenge.target_count, goal["span"])}'
    else:
        text = f'{name} 기간 동안 {challenge.target_amount:,}원 이하'
    return {
        **goal, 'text': text,
        'value_label': rules.LOG_VALUE_LABELS[goal['type']], 'value_max': rules.LOG_VALUE_MAX[goal['type']],
    }


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def challenge_logs(request, challenge_pk):
    """내 일일 기록과 달성 현황. ?month=YYYY-MM 이면 그 달 기록만 (달성 현황은 항상 전체 기간)"""
    challenge, membership = _logbook(request, challenge_pk)
    records = log_rules.user_logs(challenge, request.user)
    results = log_rules.judge(challenge, records)
    shown = records
    month = request.query_params.get('month')
    if month:
        first = parse_date(f'{month}-01', 'month')
        shown = [log for log in records if (log.date.year, log.date.month) == (first.year, first.month)]
    return Response({
        'rule': _rule(challenge),
        'records': [_record(log, results) for log in shown],
        'summary': log_rules.summary(challenge, membership, records),
    })


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def challenge_log_ledger(request, challenge_pk, day):
    """그날 가계부로 계산한 기록 제안값 (가계부에서 불러오기). 본인 가계부만 읽고 저장하지 않습니다."""
    challenge, membership = _logbook(request, challenge_pk, write=True)
    date = parse_date(day, 'date')
    log_rules.check_date(challenge, membership, date)
    return Response(log_rules.ledger_value(challenge, request.user, date))


@api_view(['PUT', 'DELETE'])
@permission_classes([IsAuthenticated])
def challenge_log_detail(request, challenge_pk, day):
    """PUT 하루 기록 추가·수정 {"value": 3000} / DELETE 기록 지우기 (미기록으로 돌아감)"""
    challenge, membership = _logbook(request, challenge_pk, write=True)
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
    value_max = rules.LOG_VALUE_MAX[log_rules.goal(challenge)['type']]
    if value > value_max:
        raise ValidationError({'value': f'{value_max:,} 이하로 입력해 주세요.'})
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
    records = log_rules.user_logs(challenge, request.user)
    body = _record(log, log_rules.judge(challenge, records))
    body['summary'] = log_rules.summary(challenge, membership, records)
    return Response(body, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)
