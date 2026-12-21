from django.urls import path

from . import views

urlpatterns = [
    path('questions/', views.questions),
    path('types/', views.SpendingTypeListView.as_view()),
    path('types/<str:code>/', views.SpendingTypeDetailView.as_view()),
    path('results/', views.ResultListCreateView.as_view()),
    path('preview/', views.preview),  # 로그인 없이 결과만 계산
    path('ledger-analysis/', views.ledger_analysis),
]
