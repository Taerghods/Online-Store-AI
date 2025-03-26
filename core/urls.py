from django.contrib.auth.views import LoginView
from django.urls import path
from django.views.generic import TemplateView
from .views import *

urlpatterns = [
    path('contact/', TemplateView.as_view(template_name="contact.html"), name='contact'),
    path('about/', TemplateView.as_view(template_name="about.html"), name='about'),
    path('rules/', TemplateView.as_view(template_name="rules.html"), name='rules'),
]