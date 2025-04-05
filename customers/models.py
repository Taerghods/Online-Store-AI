from datetime import timedelta
from django.utils import timezone
import random
from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin, UserManager
from django.db import models
from core.models import TimeMixin
from rest_framework.exceptions import ValidationError
from django.core.files.images import get_image_dimensions

class CustomUserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError('Users must have an email address')
        user = self.model(email=self.normalize_email(email), **extra_fields)
        user.set_password(password)
        user.save()
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('is_active', True)

        if extra_fields.get('is_staff') is not True:
            raise ValueError('Superuser must have is_staff=True.')
        if extra_fields.get('is_superuser') is not True:
            raise ValueError('Superuser must have is_superuser=True.')
        return self.create_user(email, password, **extra_fields)


class CustomUser(AbstractBaseUser, PermissionsMixin):
    username = models.CharField(max_length=255, unique=True)
    tell = models.CharField(max_length=11, unique=True, blank=True, null=True)
    email = models.EmailField(unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    role = models.CharField(max_length=20, choices=[('manager', 'مدیر'), ('supervisor', 'ناظر'), ('operator', 'اپراتور'), ('customer', 'مشتری')], default='customer')

    is_active = models.BooleanField()
    is_staff = models.BooleanField()
    is_superuser = models.BooleanField()

    is_verified = models.BooleanField(null=True, blank=True)

    objects = CustomUserManager()
    backend = 'accounts.backend.ModelBackend'

    USERNAME_FIELD = 'username'
    REQUIRED_FIELDS = ['email']

    def __str__(self):
        return self.username

    def save(self, *args, **kwargs):
        if not self.is_superuser:
            if self.role == 'manager':
                self.is_active = True
                self.is_staff = True
                self.is_superuser = True
            elif self.role == 'supervisor':
                self.is_active = True
                self.is_staff = True
                self.is_superuser = False
            elif self.role == 'operator':
                self.is_active = True
                self.is_staff = False
                self.is_superuser = False
            else:  # 'customer'
                self.is_active = True
                self.is_staff = False
                self.is_superuser = False

        super().save(*args, **kwargs)



class Address(TimeMixin):
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='addresses')
    province = models.CharField(max_length=255)
    city = models.CharField(max_length=255)
    street = models.CharField(max_length=255)
    zip_code = models.CharField(max_length=10)

    def __str__(self):
        return f"{self.user.username} - {self.city}"


# class Otp(TimeMixin):
#     user = models.OneToOneField(CustomUser, on_delete=models.CASCADE, related_name="otp_one")
#     otp = models.CharField(max_length=5, null=True)
#     expires_at = models.DateTimeField(default=timezone.now)
#
#     def __str__(self):
#         return f'( {self.otp} ),{self.created_at}'
#
#     def generate_otp(self):
#         otp_code = str(random.randint(1000, 9999))
#         self.otp = otp_code
#         self.expires_at = timezone.now() + timedelta(minutes=3)
#         self.save()
#         return otp_code