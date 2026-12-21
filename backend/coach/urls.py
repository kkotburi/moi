from django.urls import path

from . import views

urlpatterns = [
    path('challenge-recommendations/', views.challenge_recommendations),
    path('runs/', views.runs),
    path('runs/<int:pk>/', views.run_detail),
]
