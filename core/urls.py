from django.contrib.auth.views import LoginView
from django.urls import path
from django.views.generic import TemplateView
from .views import *

urlpatterns = [
    path('', TemplateView.as_view(template_name="home.html"), name='home'),
    path('contact/', TemplateView.as_view(template_name="contact.html"), name='contact'),
    path('about/', TemplateView.as_view(template_name="about.html"), name='about'),
    path('rules/', TemplateView.as_view(template_name="rules.html"), name='rules'),
    path('sign_in/', TemplateView.as_view(template_name="sign_in.html"), name='sign_in'),
    path('sign_up/', TemplateView.as_view(template_name="sign_up.html"), name='sign_up'),
    path('profile/', TemplateView.as_view(template_name="profile.html"), name='profile'),
    path('address/', TemplateView.as_view(template_name="address.html"), name='address'),
    path('panel_manager/', TemplateView.as_view(template_name="panel_manager.html"), name='panel_manager'),
    path('panel_supervisor/', TemplateView.as_view(template_name="panel_supervisor.html"), name='panel_supervisor'),
    path('panel_operator/', TemplateView.as_view(template_name="panel_operator.html"), name='panel_operator'),
    path('panel_customer/', TemplateView.as_view(template_name="panel_customer.html"), name='panel_customer'),
    path('category_list/', TemplateView.as_view(template_name="category_list.html"), name='order'),
    path('product_list/', TemplateView.as_view(template_name="product_list.html"), name='products'),
    path('product_detail/', TemplateView.as_view(template_name="product_detail.html"), name='products'),
    path('cart/', TemplateView.as_view(template_name="cart.html"), name='cart'),
    path('test/', TemplateView.as_view(template_name="TEST.html"), name='test'),
]