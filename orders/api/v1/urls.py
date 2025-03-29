from django.urls import path
from .views import *

urlpatterns = [
    path('cart/add/', AddToCartView.as_view(), name='add-to-cart'),
    path('cart/', CartView.as_view(), name='cart'),
    path('checkout/', CheckoutView.as_view(), name='checkout'),
    path('cart/merge/', MergeCartView.as_view(), name='merge-cart'),
]