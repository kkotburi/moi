from django.urls import path

from . import views

urlpatterns = [
    path('kinds/', views.KindListView.as_view()),
    path('products/', views.ProductListView.as_view()),
    path('products/<int:pk>/', views.product_detail),
    path('nearby/product-offers/', views.nearby_product_offers),
    path('nearby/good-price-shops/', views.nearby_good_price_shops),
    path('nearby/menu-options/', views.nearby_menu_options),
    path('saving-tips/', views.saving_tips),
    path('shops/', views.ShopListView.as_view()),
    path('shops/filters/', views.shop_filters),
    path('shops/<int:pk>/', views.ShopDetailView.as_view()),
]
