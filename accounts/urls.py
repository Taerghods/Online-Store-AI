from django.contrib.auth.views import LoginView
from django.urls import path
from django.views.generic import TemplateView
from .views import *

urlpatterns = [
    path('sign_in/', TemplateView.as_view(template_name="sign_in.html"), name='sign_in'),
    path('sign_up/', TemplateView.as_view(template_name="sign_up.html"), name='sign_up'),
    path('otp/', TemplateView.as_view(template_name="otp.html"), name='otp'),
]