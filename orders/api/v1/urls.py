from django.urls import path, include
from .views import *
from rest_framework.routers import DefaultRouter


router = DefaultRouter()
# router.register(r'discountCode', DiscountCodeModelViewSet, basename='discountCode'),
router.register(r'cart', CartModelViewSet, basename='cart')
router.register(r'order', OrderModelViewSet, basename='order'),
# router.register(r'orderItem', OrderItemModelViewSet, basename='orderItem'),
# router.register(r'receipt', ReceiptModelViewSet, basename='receipt'),

urlpatterns = [
    path('', include(router.urls)),
]