from django.urls import path

from . import views

urlpatterns = [
    path('kinds/', views.KindListView.as_view()),
    path('products/', views.ProductListView.as_view()),
    path('products/<int:pk>/', views.product_detail),
    path('shops/', views.ShopListView.as_view()),
    path('shops/filters/', views.shop_filters),
    path('shops/<int:pk>/', views.ShopDetailView.as_view()),
]
