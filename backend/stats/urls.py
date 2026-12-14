from django.urls import path

from . import views

urlpatterns = [
    path('analysis/benchmark/', views.analysis_benchmark),
    path('analysis/inflation/', views.analysis_inflation),
]
