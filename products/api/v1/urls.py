from django.urls import path, include
from .views import *
from rest_framework.routers import DefaultRouter


router = DefaultRouter()
router.register(r'category', CategoryModelViewSet),
router.register(r'product', ProductModelViewSet),
router.register(r'discount', DiscountModelViewSet),
router.register(r'products_category/(?P<category_id>\d+)', ProductByCategoryViewSet, basename='products-by-category')

urlpatterns = [
    path('', include(router.urls)),
    # path('ProductDetailAPI/', ProductDetailAPIView.as_view(), name='ProductDetailAPI'),

]

