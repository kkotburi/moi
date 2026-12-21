from django.urls import path

from . import views

urlpatterns = [
    path('challenge-recommendations/', views.challenge_recommendations),
]
