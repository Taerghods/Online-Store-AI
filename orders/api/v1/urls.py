from django.urls import path, include
from .views import *
from rest_framework.routers import DefaultRouter


router = DefaultRouter()
router.register(r'discountCode', DiscountCodeModelViewSet),
router.register(r'order', OrderModelViewSet),
router.register(r'orderItem', OrderItemModelViewSet),
router.register(r'receipt', ReceiptModelViewSet)

urlpatterns = [
    path('', include(router.urls)),
]