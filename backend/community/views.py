from django.db.models import Count, Exists, OuterRef, Q
from django.shortcuts import get_object_or_404
from rest_framework import generics, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated, IsAuthenticatedOrReadOnly
from rest_framework.response import Response

from common.permissions import IsAuthorOrReadOnly

from .models import Comment, Post
from .serializers import CommentSerializer, PostDetailSerializer, PostSerializer

ORDERINGS = {
    'latest': ('-created_at',),
    'likes': ('-like_count', '-created_at'),
    'comments': ('-comment_count', '-created_at'),
}


class PostViewSet(viewsets.ModelViewSet):
    """게시글 CRUD. 목록 필터: ?q=검색어&author=아이디&following=true&ordering=likes"""
    permission_classes = [IsAuthenticatedOrReadOnly, IsAuthorOrReadOnly]

    def get_serializer_class(self):
        return PostDetailSerializer if self.action == 'retrieve' else PostSerializer

    def get_queryset(self):
        qs = Post.objects.select_related('author').annotate(
            like_count=Count('like_users', distinct=True),
            comment_count=Count('comments', distinct=True),
        )
        user = self.request.user
        if user.is_authenticated:  # 목록에서 글마다 좋아요 여부를 따로 묻지 않도록
            qs = qs.annotate(is_liked_flag=Exists(
                Post.like_users.through.objects.filter(post=OuterRef('pk'), user=user)))
        if self.action == 'retrieve':
            return qs.prefetch_related('comments__author')
        if self.action != 'list':
            return qs
        params = self.request.query_params
        if params.get('q'):
            qs = qs.filter(Q(title__icontains=params['q']) | Q(content__icontains=params['q']))
        if params.get('author'):
            qs = qs.filter(author__username=params['author'])
        if params.get('following') == 'true' and self.request.user.is_authenticated:
            qs = qs.filter(author__in=self.request.user.followings.all())
        return qs.order_by(*ORDERINGS.get(params.get('ordering'), ORDERINGS['latest']))

    def perform_create(self, serializer):
        serializer.save(author=self.request.user)

    @action(detail=True, methods=['post', 'delete'], url_path='likes', permission_classes=[IsAuthenticated])
    def likes(self, request, pk=None):
        post = get_object_or_404(Post, pk=pk)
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


class CommentListCreateView(generics.ListCreateAPIView):
    serializer_class = CommentSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    pagination_class = None

    def get_queryset(self):
        return Comment.objects.filter(post_id=self.kwargs['post_pk']).select_related('author')

    def perform_create(self, serializer):
        post = get_object_or_404(Post, pk=self.kwargs['post_pk'])
        serializer.save(post=post, author=self.request.user)


class CommentDeleteView(generics.DestroyAPIView):
    permission_classes = [IsAuthenticated, IsAuthorOrReadOnly]
    lookup_url_kwarg = 'comment_pk'

    def get_queryset(self):
        return Comment.objects.filter(post_id=self.kwargs['post_pk'])
