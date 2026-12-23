from decimal import Decimal

from django.utils import timezone
from rest_framework import serializers

from common.limits import (
    MAX_AMOUNT, MAX_CHALLENGE_DAYS, MAX_DESCRIPTION_LENGTH, MAX_MEMBERS, MAX_POST_LENGTH, MAX_TARGET_COUNT,
)

from accounts.serializers import UserBriefSerializer
from ledger.models import Category

from .models import Challenge, ChallengeComment, ChallengePost, Membership
from .rules import (
    CHALLENGE_DAYS, MAX_SUBSTITUTE_COST, RULE_TYPES, SUBSTITUTE_CUSTOM, SUBSTITUTE_MODES,
    fixed_cost_error, rule_text, rule_value_error,
)
from .services import active_memberships, is_active_member


COUNT_UNIT_TEXT = {'day': '하루', 'week': '일주일에', 'total': '기간 동안'}


def count_goal_text(count, unit):
    """'일주일에 3회 이하'처럼 목표 횟수를 문장으로"""
    return f'{COUNT_UNIT_TEXT[unit]} {count}회 이하'


def _count(obj, annotated, related):
    value = getattr(obj, annotated, None)
    return value if value is not None else getattr(obj, related).count()


class ChallengeSerializer(serializers.ModelSerializer):
    creator = UserBriefSerializer(read_only=True)
    category_name = serializers.SerializerMethodField()
    duration_days = serializers.IntegerField(read_only=True)
    status = serializers.CharField(read_only=True)
    member_count = serializers.SerializerMethodField()
    like_count = serializers.SerializerMethodField()
    post_count = serializers.SerializerMethodField()
    is_member = serializers.SerializerMethodField()
    is_liked = serializers.SerializerMethodField()
    rule_text = serializers.SerializerMethodField()
    has_calendar = serializers.BooleanField(read_only=True)
    has_logs = serializers.SerializerMethodField()

    class Meta:
        model = Challenge
        fields = (
            'id', 'creator', 'title', 'category', 'category_name', 'what', 'description',
            'start_on', 'end_on', 'duration_days', 'status', 'target_amount', 'target_text',
            'target_count', 'target_count_unit',
            'max_members', 'is_recruiting', 'is_solo', 'member_count', 'like_count', 'post_count',
            'is_member', 'is_liked', 'rule_type', 'rule_value', 'rule_text', 'has_calendar', 'has_logs',
            'created_at', 'updated_at',
        )
        extra_kwargs = {
            'what': {'required': False},  # 규칙이 있으면 규칙 문구로 채움
            'description': {'max_length': MAX_DESCRIPTION_LENGTH},
            'max_members': {'min_value': 1, 'max_value': MAX_MEMBERS},
            'target_amount': {'max_value': MAX_AMOUNT},
            'target_count': {'max_value': MAX_TARGET_COUNT},
        }

    def get_category_name(self, obj):
        return obj.category.name if obj.category else '전체'

    def get_member_count(self, obj):
        value = getattr(obj, 'member_count', None)
        return value if value is not None else active_memberships(obj).count()

    def get_like_count(self, obj):
        return _count(obj, 'like_count', 'like_users')

    def get_post_count(self, obj):
        value = getattr(obj, 'post_count', None)
        return value if value is not None else obj.posts.filter(is_private=False).count()

    def _user(self):
        request = self.context.get('request')
        return request.user if request and request.user.is_authenticated else None

    def get_is_member(self, obj):
        flag = getattr(obj, 'is_member_flag', None)
        if flag is not None:
            return flag
        return is_active_member(obj, self._user())

    def get_is_liked(self, obj):
        flag = getattr(obj, 'is_liked_flag', None)
        if flag is not None:
            return flag
        user = self._user()
        return bool(user) and obj.like_users.filter(pk=user.pk).exists()

    def get_rule_text(self, obj):
        if not obj.rule_type:
            return ''
        return rule_text(obj.category.name if obj.category else '전체', obj.rule_type, obj.rule_value)

    def get_has_logs(self, obj):
        """누군가 하루라도 기록했는지 (기록이 있으면 카테고리·시작일·목표를 못 바꿈)"""
        flag = getattr(obj, 'has_logs_flag', None)
        return flag if flag is not None else obj.logs.exists()

    def _validate_rule(self, attrs):
        """규칙은 만들 때만 정합니다. (기록이 쌓인 뒤 바뀌면 성공·실패가 달라지므로)"""
        rule_type, rule_value = attrs.get('rule_type', ''), attrs.get('rule_value')
        if self.instance:
            if ('rule_type' in attrs and rule_type != self.instance.rule_type) or (
                    'rule_value' in attrs and rule_value != self.instance.rule_value):
                raise serializers.ValidationError({'rule_type': '기록 규칙은 챌린지를 만든 뒤 바꿀 수 없어요.'})
            # 규칙 문구에 카테고리가 들어 있어 같이 고정 (예: '카페·간식 하루 1회 이하')
            if self.instance.rule_type and 'category' in attrs and attrs['category'] != self.instance.category:
                raise serializers.ValidationError({'category': '규칙이 있는 챌린지는 카테고리를 바꿀 수 없어요.'})
            return
        if not rule_type and rule_value is None:
            if not attrs.get('what', '').strip():
                raise serializers.ValidationError({'what': '무엇을 할지 적어 주세요.'})
            return
        if not rule_type or rule_value is None:
            raise serializers.ValidationError({'rule_value': '규칙 유형과 목표값을 함께 보내 주세요.'})
        if not attrs.get('category'):
            raise serializers.ValidationError({'category': '규칙이 있는 챌린지는 카테고리를 정해야 해요.'})
        request = self.context.get('request')
        fixed = fixed_cost_error(attrs['category'], getattr(request, 'user', None))  # 만드는 사람의 고정비 기준
        if fixed:
            raise serializers.ValidationError({'category': fixed})
        error = rule_value_error(rule_type, rule_value)
        if error:
            raise serializers.ValidationError({'rule_value': error})
        text = rule_text(attrs['category'].name, rule_type, rule_value)
        if not attrs.get('what', '').strip():
            attrs['what'] = text[:100]
        if not attrs.get('target_text', '').strip():
            attrs['target_text'] = text[:100]

    def _validate_goal(self, attrs):
        """목표는 금액과 횟수 중 하나만 (12/19 회의). 횟수는 기준(하루·일주일·기간 전체)과 함께.
        목표 횟수가 있으면 '일주일에 3회 이하' 같은 설명을 target_text에 채워 카드·상세·AI가 그대로 씀"""
        def current(field):
            return attrs[field] if field in attrs else getattr(self.instance, field, None)

        amount, count = current('target_amount'), current('target_count')
        unit = current('target_count_unit') or ''
        if current('rule_type'):  # 규칙이 이미 목표이므로 다른 목표를 함께 두지 않음
            if attrs.get('target_amount') is not None or attrs.get('target_count') is not None:
                raise serializers.ValidationError({'target_amount': '규칙이 있는 챌린지에는 다른 목표를 넣을 수 없어요.'})
            attrs.pop('target_count_unit', None)
            return
        had_goal = self.instance is None or self.instance.has_calendar  # 목표 없이 만든 예전 챌린지는 그대로 저장됨
        if not amount and count is None and had_goal:
            raise serializers.ValidationError({'target_amount': '목표 금액이나 횟수를 정해 주세요. 성공 캘린더의 기준이 돼요.'})
        if amount is not None and count is not None:
            raise serializers.ValidationError({'target_count': '목표는 금액과 횟수 중 하나만 정해 주세요.'})
        if count is None:
            if unit:
                attrs['target_count_unit'] = ''
            if self.instance and self.instance.target_count is not None and 'target_count' in attrs:
                attrs['target_text'] = ''  # 횟수 목표를 지우면 자동으로 채웠던 설명도 지움
            return
        if not unit:
            raise serializers.ValidationError({'target_count_unit': '횟수 기준(하루·일주일·기간 전체)을 골라 주세요.'})
        attrs['target_text'] = count_goal_text(count, unit)

    def _validate_recorded(self, attrs):
        """기록이 쌓인 뒤 기준이 바뀌면 이미 적은 성공·실패가 달라지므로 막음 (종료일은 바꿀 수 있음)"""
        fields = ('category', 'start_on', 'target_amount', 'target_count', 'target_count_unit')
        if not self.instance or self.instance.category is None:  # 예전 '전체' 챌린지는 카테고리를 골라야 저장되므로 둠
            return
        if self.instance.rule_type:  # 카테고리·목표는 규칙 검사가 이미 막음
            fields = ('start_on',)
        changed = [f for f in fields if f in attrs and attrs[f] != getattr(self.instance, f)]
        if changed and self.instance.logs.exists():
            raise serializers.ValidationError({changed[0]: '이미 기록이 있어서 카테고리·시작일·목표는 바꿀 수 없어요.'})

    def _validate_solo(self, attrs):
        """혼자 하기: 모집하지 않고 정원 1명. 함께 → 혼자는 다른 활동 멤버가 없을 때만"""
        was_solo = bool(self.instance and self.instance.is_solo)
        is_solo = attrs.get('is_solo', was_solo)
        if is_solo:
            if self.instance and not was_solo and active_memberships(self.instance).exclude(
                    user=self.instance.creator).exists():
                raise serializers.ValidationError({'is_solo': '다른 멤버가 있어서 혼자 하기로 바꿀 수 없어요.'})
            attrs['is_recruiting'] = False
            attrs['max_members'] = 1
        elif was_solo:  # 혼자 → 함께: 따로 정하지 않으면 모집 시작·정원 없음
            attrs.setdefault('is_recruiting', True)
            attrs.setdefault('max_members', None)

    def _validate_category(self, attrs):
        """카테고리는 반드시 하나 (12/19 회의). 예전 '전체'(비어 있음) 챌린지는 그대로 두되,
        수정 화면에서 카테고리를 보내면 골라야 저장됨 (모집 여부만 바꾸는 요청 등은 영향 없음)"""
        if self.instance is None or 'category' in attrs:
            if not attrs.get('category'):
                raise serializers.ValidationError({'category': '카테고리를 골라 주세요.'})

    def _validate_start(self, attrs):
        """시작일은 오늘부터. 수정할 때는 시작일을 바꾸는 경우에만 확인 (이미 시작한 챌린지는 그대로 저장 가능)"""
        start = attrs.get('start_on')
        if start is None or (self.instance and start == self.instance.start_on):
            return
        if start < timezone.localdate():
            raise serializers.ValidationError({'start_on': '시작일은 오늘이나 그 뒤로 정해 주세요.'})

    def validate(self, attrs):
        self._validate_category(attrs)
        self._validate_start(attrs)
        self._validate_rule(attrs)
        self._validate_goal(attrs)
        self._validate_recorded(attrs)
        self._validate_solo(attrs)
        start = attrs.get('start_on', getattr(self.instance, 'start_on', None))
        end = attrs.get('end_on', getattr(self.instance, 'end_on', None))
        if start and end and start > end:
            raise serializers.ValidationError({'end_on': '종료일은 시작일보다 같거나 늦어야 해요.'})
        if start and end and (end - start).days + 1 > MAX_CHALLENGE_DAYS:
            raise serializers.ValidationError({'end_on': f'챌린지 기간은 최대 {MAX_CHALLENGE_DAYS}일이에요.'})
        max_members = attrs.get('max_members')
        if self.instance and max_members and max_members < active_memberships(self.instance).count():
            raise serializers.ValidationError({'max_members': '현재 멤버 수보다 적게 정할 수 없어요.'})
        return attrs


class MembershipSerializer(serializers.ModelSerializer):
    user = UserBriefSerializer(read_only=True)

    class Meta:
        model = Membership
        fields = ('id', 'user', 'joined_at')  # 활동 중인 멤버만 보냄


class ChallengeCommentSerializer(serializers.ModelSerializer):
    author = UserBriefSerializer(read_only=True)

    class Meta:
        model = ChallengeComment
        fields = ('id', 'post', 'author', 'content', 'created_at')
        read_only_fields = ('post',)


class AuthoredPostSerializer(serializers.ModelSerializer):
    """프로필의 '작성한 글' 한 줄: 어느 챌린지에 쓴 글인지 함께"""
    challenge_title = serializers.CharField(source='challenge.title', read_only=True)
    relevance_display = serializers.CharField(source='get_relevance_display', read_only=True)
    comment_count = serializers.IntegerField(read_only=True)
    like_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = ChallengePost
        fields = ('id', 'challenge', 'challenge_title', 'title', 'content', 'is_private', 'relevance',
                  'relevance_display', 'comment_count', 'like_count', 'created_at')
        read_only_fields = fields


class ChallengePostSerializer(serializers.ModelSerializer):
    author = UserBriefSerializer(read_only=True)
    relevance_display = serializers.CharField(source='get_relevance_display', read_only=True)
    comment_count = serializers.SerializerMethodField()
    like_count = serializers.SerializerMethodField()
    is_liked = serializers.SerializerMethodField()
    # 사진 [{id, url}] (12/22). 올리기·지우기는 뷰가 multipart 의 images·remove_images 로 처리 (challenges/post_images.py)
    images = serializers.SerializerMethodField()

    class Meta:
        model = ChallengePost
        fields = (
            'id', 'challenge', 'author', 'title', 'content', 'is_private', 'relevance', 'relevance_display',
            'relevance_reason', 'comment_count', 'like_count', 'is_liked', 'images', 'created_at', 'updated_at',
        )
        read_only_fields = ('challenge', 'relevance', 'relevance_reason')
        extra_kwargs = {'is_private': {'required': False}}

    def get_images(self, obj):
        from .post_images import serialize
        return serialize(obj.images.all(), self.context.get('request'))

    def validate_title(self, value):
        if not value.strip():
            raise serializers.ValidationError('제목을 입력해 주세요.')
        return value.strip()

    def validate_content(self, value):
        if not value.strip():
            raise serializers.ValidationError('내용을 입력해 주세요.')
        if len(value) > MAX_POST_LENGTH:
            raise serializers.ValidationError(f'본문은 {MAX_POST_LENGTH:,}자까지 쓸 수 있어요.')
        return value

    def validate_is_private(self, value):
        if self.instance and value != self.instance.is_private:
            raise serializers.ValidationError('공개 여부는 글을 쓴 뒤 바꿀 수 없어요.')
        return value

    def get_comment_count(self, obj):
        return _count(obj, 'comment_count', 'comments')

    def get_like_count(self, obj):
        return _count(obj, 'like_count', 'like_users')

    def get_is_liked(self, obj):
        flag = getattr(obj, 'is_liked_flag', None)
        if flag is not None:
            return flag
        request = self.context.get('request')
        return bool(request and request.user.is_authenticated
                    and obj.like_users.filter(pk=request.user.pk).exists())


class ChallengePostDetailSerializer(ChallengePostSerializer):
    comments = ChallengeCommentSerializer(many=True, read_only=True)

    class Meta(ChallengePostSerializer.Meta):
        fields = ChallengePostSerializer.Meta.fields + ('comments',)


class QuickInputSerializer(serializers.Serializer):
    """가계부 기록이 없을 때 쓰는 간편 입력"""
    daily_count = serializers.DecimalField(max_digits=3, decimal_places=1, min_value=Decimal('0.1'),
                                           max_value=Decimal('20'))
    unit_price = serializers.IntegerField(min_value=100, max_value=1_000_000)


class SubstituteOptionsSerializer(serializers.Serializer):
    """줄인 결제를 무엇으로 대신할지: 기본값 / 직접 입력(unit_cost) / 대신하지 않음"""
    mode = serializers.ChoiceField(choices=SUBSTITUTE_MODES)
    unit_cost = serializers.IntegerField(min_value=0, max_value=MAX_SUBSTITUTE_COST, required=False)

    def validate(self, attrs):
        if attrs['mode'] == SUBSTITUTE_CUSTOM and 'unit_cost' not in attrs:
            raise serializers.ValidationError({'unit_cost': '대체 비용을 입력해 주세요.'})
        if attrs['mode'] != SUBSTITUTE_CUSTOM and 'unit_cost' in attrs:
            raise serializers.ValidationError({'unit_cost': '대체 비용은 직접 입력을 골랐을 때만 보내 주세요.'})
        return attrs


class SimulationInputSerializer(serializers.Serializer):
    """시뮬레이션이 같이 쓰는 입력: 카테고리·기간·간편 입력·대체 비용"""
    # 하나면 category, 여러 개를 합쳐 계산하려면 categories (둘 중 하나만)
    category = serializers.PrimaryKeyRelatedField(queryset=Category.objects.all(), required=False)
    categories = serializers.PrimaryKeyRelatedField(
        queryset=Category.objects.all(), many=True, required=False, allow_empty=False)
    start = serializers.DateField()
    end = serializers.DateField()
    quick = QuickInputSerializer(required=False)
    substitute_options = SubstituteOptionsSerializer(required=False)  # 없으면 기본값

    def validate(self, attrs):
        if ('category' in attrs) == ('categories' in attrs):
            raise serializers.ValidationError({'category': '카테고리를 골라 주세요. (category와 categories 중 하나만)'})
        picked = {c.pk: c for c in attrs.get('categories') or [attrs['category']]}  # 같은 카테고리는 한 번만
        attrs['categories'] = sorted(picked.values(), key=lambda c: (c.order, c.pk))
        if attrs.get('quick') and len(picked) > 1:
            raise serializers.ValidationError({'quick': '간편 입력은 카테고리를 하나만 골랐을 때 쓸 수 있어요.'})
        if attrs.get('substitute_options', {}).get('mode') == SUBSTITUTE_CUSTOM and len(picked) > 1:
            # 카테고리마다 대신하는 것이 달라 금액 하나로 정할 수 없음
            raise serializers.ValidationError({
                'substitute_options': '대체 비용은 카테고리를 하나만 골랐을 때 직접 입력할 수 있어요.'})
        return attrs


class RulePreviewSerializer(SimulationInputSerializer):
    """챌린지 규칙 시뮬레이션 입력. rule_type·rule_value 를 비우면 기준 데이터와 선택 범위만 돌려줍니다."""
    rule_type = serializers.ChoiceField(choices=RULE_TYPES, required=False)
    rule_value = serializers.IntegerField(min_value=0, max_value=MAX_AMOUNT, required=False)
    challenge_days = serializers.ChoiceField(choices=CHALLENGE_DAYS, required=False)

    def validate(self, attrs):
        if ('rule_type' in attrs) != ('rule_value' in attrs):
            raise serializers.ValidationError({'rule_value': '규칙 유형과 목표값을 함께 보내 주세요.'})
        return super().validate(attrs)


class ChallengeLogSerializer(serializers.Serializer):
    """하루 기록 저장 (값의 범위는 챌린지 규칙에 따라 view 에서 다시 확인)"""
    value = serializers.IntegerField(min_value=0)
