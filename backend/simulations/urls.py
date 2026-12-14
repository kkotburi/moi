from django.urls import path

from . import views

urlpatterns = [
    path('', views.simulation_list),
    path('preview/', views.preview),
    path('<int:pk>/', views.simulation_detail),
]
