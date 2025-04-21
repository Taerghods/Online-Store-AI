from django.urls import path, include
from .views import *
from rest_framework.routers import DefaultRouter


router = DefaultRouter()
router.register(r'category', CategoryModelViewSet),
router.register(r'product', ProductModelViewSet),
router.register(r'discount', DiscountModelViewSet),

urlpatterns = [
    path('', include(router.urls)),
    path('CategoryProductsAPI/', CategoryProductsAPIView.as_view(), name='CategoryProductsAPI'),
]