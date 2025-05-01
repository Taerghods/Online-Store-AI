from django.urls import path, include
from .views import *
from rest_framework.routers import DefaultRouter
from rest_framework_nested import routers


router = DefaultRouter()
router.register(r'category', CategoryModelViewSet, basename='category'),
router.register(r'product', ProductModelViewSet, basename='product'),
router.register(r'discount', DiscountModelViewSet),
router.register(r'productsByCategory/(?P<category_id>\d+)', ProductByCategoryViewSet, basename='productsByCategory')

urlpatterns = [
    path('', include(router.urls)),
    path('product-count/', ProductCountView.as_view(), name='product-count'),
]