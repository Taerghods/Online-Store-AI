from django.contrib.auth.views import LoginView
from django.urls import path
from django.views.generic import TemplateView
from .views import *

urlpatterns = [
    path('contact/', TemplateView.as_view(template_name="contact.html"), name='contact'),
    path('about/', TemplateView.as_view(template_name="about.html"), name='about'),
    path('rules/', TemplateView.as_view(template_name="rules.html"), name='rules'),
    path('sign_in/', TemplateView.as_view(template_name="sign_in.html"), name='sign_in'),
    path('sign_up/', TemplateView.as_view(template_name="sign_up.html"), name='sign_up'),
    path('otp/', TemplateView.as_view(template_name="otp.html"), name='otp'),
    path('panel_manager/', TemplateView.as_view(template_name="panel_manager.html"), name='panel_manager'),
    path('panel_supervisor/', TemplateView.as_view(template_name="panel_supervisor.html"), name='panel_supervisor'),
    path('panel_operator/', TemplateView.as_view(template_name="panel_operator.html"), name='panel_operator'),
    path('panel_customer/', TemplateView.as_view(template_name="panel_customer.html"), name='panel_customer'),
    path('order/', TemplateView.as_view(template_name="order.html"), name='order'),
    path('', TemplateView.as_view(template_name="home.html"), name='home'),
    path('products/', TemplateView.as_view(template_name="products.html"), name='products'),
    path('test/', TemplateView.as_view(template_name="TEST.html"), name='test'),
]

