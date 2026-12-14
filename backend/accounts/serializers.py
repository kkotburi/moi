from dj_rest_auth.registration.serializers import RegisterSerializer
from django.contrib.auth import get_user_model
from rest_framework import serializers

from surveys.serializers import SpendingTypeBriefSerializer

User = get_user_model()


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


class UserDetailsSerializer(serializers.ModelSerializer):
    """내 정보 조회·프로필 수정 (accounts/user/)"""
    spending_type = SpendingTypeBriefSerializer(read_only=True)

    class Meta:
        model = User
        fields = ('id', 'username', 'email', 'nickname', 'bio', 'household_size', 'spending_type', 'date_joined')
        read_only_fields = ('id', 'username', 'spending_type', 'date_joined')
        extra_kwargs = {'nickname': {'allow_null': False, 'allow_blank': False}}

    def validate_nickname(self, value):
        return validate_unique_nickname(value, self.instance)


class UserBriefSerializer(serializers.ModelSerializer):
    """글·댓글·멤버 목록에 붙는 짧은 사용자 정보"""

    class Meta:
        model = User
        fields = ('id', 'username', 'nickname')


class ProfileSerializer(serializers.ModelSerializer):
    spending_type = SpendingTypeBriefSerializer(read_only=True)
    follower_count = serializers.IntegerField(source='followers.count', read_only=True)
    following_count = serializers.IntegerField(source='followings.count', read_only=True)
    post_count = serializers.IntegerField(source='posts.count', read_only=True)
    challenge_count = serializers.IntegerField(source='joined_challenges.count', read_only=True)
    is_following = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = (
            'id', 'username', 'nickname', 'bio', 'spending_type', 'date_joined',
            'follower_count', 'following_count', 'post_count', 'challenge_count', 'is_following',
        )

    def get_is_following(self, obj):
        user = self.context['request'].user
        return user.is_authenticated and obj.followers.filter(pk=user.pk).exists()
