from rest_framework import serializers

from accounts.serializers import UserBriefSerializer

from .models import Comment, Post


class CommentSerializer(serializers.ModelSerializer):
    author = UserBriefSerializer(read_only=True)

    class Meta:
        model = Comment
        fields = ('id', 'post', 'author', 'content', 'created_at')
        read_only_fields = ('post',)


class PostSerializer(serializers.ModelSerializer):
    author = UserBriefSerializer(read_only=True)
    like_count = serializers.SerializerMethodField()
    comment_count = serializers.SerializerMethodField()
    is_liked = serializers.SerializerMethodField()

    class Meta:
        model = Post
        fields = (
            'id', 'author', 'title', 'content', 'like_count', 'comment_count', 'is_liked',
            'created_at', 'updated_at',
        )

    def get_like_count(self, obj):
        value = getattr(obj, 'like_count', None)
        return value if value is not None else obj.like_users.count()

    def get_comment_count(self, obj):
        value = getattr(obj, 'comment_count', None)
        return value if value is not None else obj.comments.count()

    def get_is_liked(self, obj):
        flag = getattr(obj, 'is_liked_flag', None)
        if flag is not None:
            return flag
        request = self.context.get('request')
        return bool(request and request.user.is_authenticated
                    and obj.like_users.filter(pk=request.user.pk).exists())


class PostDetailSerializer(PostSerializer):
    comments = CommentSerializer(many=True, read_only=True)

    class Meta(PostSerializer.Meta):
        fields = PostSerializer.Meta.fields + ('comments',)
