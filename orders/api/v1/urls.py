from django.urls import path, include
from rest_framework.routers import DefaultRouter
from orders.api.v1.views import *


router = DefaultRouter()
# router.register(r'discountCode', DiscountCodeModelViewSet, basename='discountCode'),
router.register(r'recent', RecentModelViewSet, basename='recent'),


urlpatterns = [
    path('', include(router.urls)),
    path('cart/', CartView.as_view(), name='cart'),
    path('cart/<int:product_id>/', CartView.as_view(), name='cart_item'),
    path('checkout/', CheckoutView.as_view(), name='checkout'),
]