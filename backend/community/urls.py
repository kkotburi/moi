from django.urls import include, path
from rest_framework.routers import SimpleRouter

from . import views

router = SimpleRouter()
router.register('', views.PostViewSet, basename='post')

urlpatterns = [
    path('<int:post_pk>/comments/', views.CommentListCreateView.as_view()),
    path('<int:post_pk>/comments/<int:comment_pk>/', views.CommentDeleteView.as_view()),
    path('', include(router.urls)),
]
