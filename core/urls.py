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
    path('panel_customer/', TemplateView.as_view(template_name="panel_customer.html"), name='panel_customer'),
    path('product_detail/<int:pk>/', TemplateView.as_view(template_name="product_detail.html"), name='product_detail'),
    path('cart/', TemplateView.as_view(template_name="cart.html"), name='cart'),
    path('order/', TemplateView.as_view(template_name="order.html"), name='order'),
    path('recent_orders/', TemplateView.as_view(template_name="recent_orders.html"), name='recent_orders'),
    path('order_history/', TemplateView.as_view(template_name="order_history.html"), name='order_history'),
    path('test/', TemplateView.as_view(template_name="TEST.html"), name='test1'),
    path('test2/', TemplateView.as_view(template_name="TEST2.html"), name='test2'),
]