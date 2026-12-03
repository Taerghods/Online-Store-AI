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
    path('orders/<int:order_id>/returns/', OrderReturnRequestView.as_view(), name='order-return-requests'),
    path('returns/<int:return_id>/review/', ReturnRequestReviewView.as_view(), name='return-request-review'),
    path('returns/<int:return_id>/receive/', ReturnRequestReceiveView.as_view(), name='return-request-receive'),
    path('refunds/<int:refund_id>/status/', RefundStatusUpdateView.as_view(), name='refund-status-update'),
    path('orders/<int:order_id>/cancel/', OrderCancelView.as_view(), name='order-cancel'),
    path('orders/<int:order_id>/shipment/', OrderShipmentUpdateView.as_view(), name='order-shipment-update'),
    path('orders/<int:order_id>/status/', OrderStatusUpdateView.as_view(), name='order-status-update'),
    path('history/', OrderHistoryView.as_view(), name='order-history'),
    path('payment/zarinpal/<int:order_id>/', ZarinPalPaymentStartView.as_view(), name='zarinpal-payment-start'),
    path('payment/zarinpal/callback/', ZarinPalCallbackView.as_view(), name='zarinpal-callback'),
]