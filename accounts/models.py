from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator
from django.utils.translation import gettext_lazy as _
from core.models import TimeMixin


class CustomUserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError('Users must have an email address')

        if extra_fields.get("is_superuser"):
            raise ValueError("Cannot create superuser with create_user. Use create_superuser instead.")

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

        user = self.model(email=self.normalize_email(email), **extra_fields)
        user.set_password(password)
        user.save()
        return user


class CustomUser(AbstractBaseUser, PermissionsMixin):
    class Meta:
        verbose_name = "کاربر"
        verbose_name_plural = "کاربرها"

    class Roles(models.TextChoices):
        MANAGER = 'manager', 'مدیر'
        SUPERVISOR = 'supervisor', 'ناظر'
        OPERATOR = 'operator', 'اپراتور'
        CUSTOMER = 'customer', 'مشتری'


    username = models.CharField(max_length=255, unique=True, verbose_name=_("نام"))
    # tell = models.CharField(max_length=13, validators=[iran_phone_regex], unique=True, blank=True, null=True, verbose_name=_("تلفن"))
    tell = models.CharField(max_length=13, unique=True, blank=True, null=True, verbose_name=_("تلفن"))
    email = models.EmailField(unique=True, verbose_name=_("ایمیل"))
    created_at = models.DateTimeField(auto_now_add=True, verbose_name=_("تاریخ ایجاد"))
    updated_at = models.DateTimeField(auto_now=True, verbose_name=_("تاریخ ویرایش"))
    role = models.CharField(max_length=20, choices=Roles.choices, default=Roles.CUSTOMER, null=True, blank=True, verbose_name=_("نقش"))

    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    is_superuser = models.BooleanField(default=False)

    is_verified = models.BooleanField(null=True, blank=True)

    objects = CustomUserManager()

    USERNAME_FIELD = 'username'
    REQUIRED_FIELDS = ['email']

    def __str__(self):
        return self.username

    def save(self, *args, **kwargs):
        if self.is_superuser:
            self.role = None
        else:
            if self.role == 'supervisor':
                self.is_active = True
                self.is_staff = True
                self.is_superuser = False
            elif self.role == 'manager':
                self.is_active = True
                self.is_staff = True
                self.is_superuser = False
            elif self.role == 'operator':
                self.is_active = True
                self.is_staff = True
                self.is_superuser = False
            else:  # customer
                self.is_active = True
                self.is_staff = False
                self.is_superuser = False

        super().save(*args, **kwargs)


class Address(TimeMixin):
    class Meta:
        verbose_name = "آدرس"
        verbose_name_plural = "آدرس ها"

    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='addresses', verbose_name=_("کاربر"))
    # country = models.CharField(max_length=255, default="Iran", verbose_name=_("کشور"))
    province = models.CharField(max_length=255, verbose_name=_("استان"))
    city = models.CharField(max_length=255, verbose_name=_("شهر"))
    street = models.CharField(max_length=255, verbose_name=_("خیابان"))
    zip_code = models.CharField(max_length=10, verbose_name=_("کدپستی"))
    is_default = models.BooleanField(default=False)
    latitude = models.DecimalField(
        max_digits=9, decimal_places=6, null=True, blank=True,
        validators=[MinValueValidator(-90), MaxValueValidator(90)],
        verbose_name=_("عرض جغرافیایی"),
    )
    longitude = models.DecimalField(
        max_digits=9, decimal_places=6, null=True, blank=True,
        validators=[MinValueValidator(-180), MaxValueValidator(180)],
        verbose_name=_("طول جغرافیایی"),
    )

    def __str__(self):
        return f"{self.user.username} - {self.city}"