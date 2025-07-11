from django.urls import path, include
from .views import *
from rest_framework.routers import DefaultRouter


router = DefaultRouter()
router.register(r'user', CustomUserModelViewSet),
router.register(r'address', AddressModelViewSet),

urlpatterns = [
    path('', include(router.urls)),
    path('VerifyOtpAPI/', VerifyOtpAPIView.as_view(), name='verify_otp'),
    path('SignUpAPI/', SignUpAPIView.as_view(), name='SignUpAPI'),
    path('SignInPassAPI/', SignInPassAPIView.as_view(), name='SignInPassAPI'),
    path('SendOtpAPI/', SendOtpAPIView.as_view(), name='SendOtpAPI'),
    path('SignInOtpAPI/', SignInOtpAPIView.as_view(), name='SignInOtpAPI'),
    path('SignOutAPI/', SignOutAPIView.as_view(), name='SignOutAPI'),

    path('ProfileAPI/', ProfileAPIView.as_view(), name='ProfileAPI'),
    # path('AddressAPI/', AddressAPIView.as_view(), name='AddressAPI'),
]
