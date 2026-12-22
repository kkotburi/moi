from django.urls import include, path
from rest_framework.routers import SimpleRouter

from . import views

router = SimpleRouter()
router.register('challenges', views.ChallengeViewSet, basename='challenge')

urlpatterns = [
    path('recommendations/challenges/', views.recommendations),
    path('challenge-posts/', views.AuthoredPostListView.as_view()),  # 프로필의 작성한 글 ?author=
    path('challenges/rule-preview/', views.rule_preview),  # 라우터의 challenges/<pk>/ 보다 먼저
    path('challenges/rule-compare/', views.rule_compare),
    path('challenges/<int:challenge_pk>/logs/', views.challenge_logs),
    path('challenges/<int:challenge_pk>/logs/<str:day>/', views.challenge_log_detail),
    path('challenges/<int:challenge_pk>/logs/<str:day>/ledger/', views.challenge_log_ledger),
    path('challenges/<int:challenge_pk>/posts/', views.ChallengePostListCreateView.as_view()),
    path('challenges/<int:challenge_pk>/posts/<int:post_pk>/', views.ChallengePostDetailView.as_view()),
    path('challenges/<int:challenge_pk>/posts/<int:post_pk>/likes/', views.challenge_post_likes),
    path('challenges/<int:challenge_pk>/posts/<int:post_pk>/comments/',
         views.ChallengeCommentListCreateView.as_view()),
    path('challenges/<int:challenge_pk>/posts/<int:post_pk>/comments/<int:comment_pk>/',
         views.ChallengeCommentDeleteView.as_view()),
    path('', include(router.urls)),
]
