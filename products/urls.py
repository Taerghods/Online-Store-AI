from django.contrib.auth.views import LoginView
from django.urls import path
from django.views.generic import TemplateView
from .views import *

urlpatterns = [
    path('home/', TemplateView.as_view(template_name="home.html"), name='home'),

]