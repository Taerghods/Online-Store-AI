from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models
from django.utils.translation import gettext_lazy as _
from core.models import TimeMixin


class CustomUserManager(BaseUserManager):
    def create_user(self, username, email, password=None, **extra_fields):
        if not username:
            raise ValueError(_('The Username field must be set'))
        if not email:
            raise ValueError(_('The Email field must be set'))
        email = self.normalize_email(email)
        user = self.model(username=username, email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, username, email, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        return self.create_user(username, email, password, **extra_fields)

class CustomUser(AbstractUser):
    email = models.EmailField(_('email address'), unique=True)
    phone_number = models.CharField(_('phone number'), max_length=15, blank=True, null=True)
    is_deleted = models.BooleanField(_('deleted'), default=False)

    objects = CustomUserManager()
    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['username']

    def __str__(self):
        return self.username

class Address(TimeMixin):
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='addresses')
    province = models.CharField(_('province'), max_length=255)
    city = models.CharField(_('city'), max_length=255)
    street = models.CharField(_('street'), max_length=255)
    zip_code = models.CharField(_('postal code'), max_length=10)
    is_deleted = models.BooleanField(_('deleted'), default=False)

    def __str__(self):
        return f"{self.title} - {self.city}"