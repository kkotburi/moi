from django.urls import path

from . import views

urlpatterns = [
    path('<str:username>/', views.profile_detail),
    path('<str:username>/follow/', views.follow),
    path('<str:username>/followers/', views.followers),
    path('<str:username>/followings/', views.followings),
]
