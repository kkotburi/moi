from django.urls import include, path
from rest_framework.routers import SimpleRouter

from . import views

router = SimpleRouter()
router.register('expenses', views.ExpenseViewSet, basename='expense')

urlpatterns = [
    path('categories/', views.CategoryListView.as_view()),
    path('analysis/summary/', views.analysis_summary),
    path('', include(router.urls)),
]
