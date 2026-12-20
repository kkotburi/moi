from dj_rest_auth.registration.serializers import RegisterSerializer
from dj_rest_auth.serializers import PasswordChangeSerializer as BasePasswordChangeSerializer
from django.contrib.auth import get_user_model
from rest_framework import serializers

from ledger.models import Category
from ledger.patterns import fixed_cost_codes
from surveys.serializers import SpendingTypeBriefSerializer

User = get_user_model()


class AvatarMixin(serializers.Serializer):
    """프로필 사진 주소 (없으면 빈 문자열 → 화면은 닉네임 첫 글자 동그라미)"""
    avatar = serializers.SerializerMethodField()

    def get_avatar(self, obj):
        from .avatar import avatar_url
        return avatar_url(obj, self.context.get('request'))


def validate_unique_nickname(value, instance=None):
    qs = User.objects.filter(nickname=value)
    if instance is not None:
        qs = qs.exclude(pk=instance.pk)
    if qs.exists():
        raise serializers.ValidationError('이미 사용 중인 닉네임이에요.')
    return value


class CustomRegisterSerializer(RegisterSerializer):
    nickname = serializers.CharField(max_length=20)
    email = serializers.EmailField(required=False, allow_blank=True)  # 이메일은 선택
    household_size = serializers.ChoiceField(choices=User.HOUSEHOLD_CHOICES, required=False, default=1)

    def validate_nickname(self, value):
        return validate_unique_nickname(value)

    def custom_signup(self, request, user):
        user.nickname = self.validated_data['nickname']
        user.household_size = self.validated_data.get('household_size', 1)
        user.save(update_fields=['nickname', 'household_size'])


class PasswordChangeSerializer(BasePasswordChangeSerializer):
    """비밀번호 변경: 현재 비밀번호를 확인하고(OLD_PASSWORD_FIELD_ENABLED), 같은 새 비밀번호는 받지 않음"""

    def validate_old_password(self, value):
        if self.user and not self.user.check_password(value):
            raise serializers.ValidationError('현재 비밀번호가 맞지 않아요.')
        return value

    def custom_validation(self, attrs):
        if self.user and self.user.check_password(attrs.get('new_password1', '')):
            raise serializers.ValidationError({'new_password1': ['지금 비밀번호와 다른 비밀번호로 정해 주세요.']})


class UserDetailsSerializer(AvatarMixin, serializers.ModelSerializer):
    """내 정보 조회·프로필 수정 (accounts/user/)"""
    spending_type = SpendingTypeBriefSerializer(read_only=True)

    class Meta:
        model = User
        fields = ('id', 'username', 'email', 'nickname', 'bio', 'household_size', 'spending_type', 'date_joined',
                  'fixed_cost_codes', 'avatar')
        read_only_fields = ('id', 'username', 'spending_type', 'date_joined')
        extra_kwargs = {'nickname': {'allow_null': False, 'allow_blank': False}}

    def validate_nickname(self, value):
        return validate_unique_nickname(value, self.instance)

    def validate_fixed_cost_codes(self, value):
        """고정비 카테고리: 있는 카테고리 code 목록 (빈 목록 = 고정비 없음, null = 기본값으로 되돌림)"""
        if value is None:
            return None
        if not isinstance(value, list) or not all(isinstance(code, str) for code in value):
            raise serializers.ValidationError('카테고리 code 목록으로 보내 주세요.')
        codes = sorted(set(value))
        known = set(Category.objects.filter(code__in=codes).values_list('code', flat=True))
        if len(known) != len(codes):
            raise serializers.ValidationError('없는 카테고리가 있어요.')
        return codes

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data['fixed_cost_codes'] = sorted(fixed_cost_codes(instance))  # 아직 안 골랐으면 기본값을 보여 줌
        return data


class UserBriefSerializer(AvatarMixin, serializers.ModelSerializer):
    """글·댓글·멤버 목록에 붙는 짧은 사용자 정보"""

    class Meta:
        model = User
        fields = ('id', 'username', 'nickname', 'avatar')


class ProfileSerializer(AvatarMixin, serializers.ModelSerializer):
    spending_type = SpendingTypeBriefSerializer(read_only=True)
    follower_count = serializers.IntegerField(source='followers.count', read_only=True)
    following_count = serializers.IntegerField(source='followings.count', read_only=True)
    post_count = serializers.IntegerField(source='posts.count', read_only=True)
    challenge_count = serializers.SerializerMethodField()
    is_following = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = (
            'id', 'username', 'nickname', 'avatar', 'bio', 'spending_type', 'date_joined',
            'follower_count', 'following_count', 'post_count', 'challenge_count', 'is_following',
        )

    def get_challenge_count(self, obj):
        """지금 참여 중인 챌린지 수 (나간 모임 제외). 남의 혼자 하기 챌린지는 세지 않음 — 프로필 '참여한 챌린지' 목록과 같게"""
        qs = obj.memberships.filter(left_at__isnull=True)
        user = self.context['request'].user
        if not (user.is_authenticated and user.pk == obj.pk):
            qs = qs.filter(challenge__is_solo=False)
        return qs.count()

    def get_is_following(self, obj):
        user = self.context['request'].user
        return user.is_authenticated and obj.followers.filter(pk=user.pk).exists()
