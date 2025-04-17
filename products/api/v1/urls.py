from django.urls import path, include
from .views import *
from rest_framework.routers import DefaultRouter


router = DefaultRouter()
router.register(r'category', CategoryModelViewSet),
router.register(r'product', ProductModelViewSet),
router.register(r'discount', DiscountModelViewSet)

urlpatterns = [
    path('', include(router.urls)),
    # path('ProductList/', ProductListView.as_view(), name='ProductList'),
    path('ProductByCategory/', ProductByCategoryAPIView.as_view(), name='ProductByCategory'),
    path('CategoryShowAPI/', CategoryShowAPIView.as_view(), name='CategoryShowAPI'),
    path('ProductShowAPI/', ProductShowAPIView.as_view(), name='ProductShowAPI'),



]