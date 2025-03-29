from datetime import timedelta

from celery.schedules.BaseSchedule import now
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models

class Category(models.Model):
    name = models.CharField(max_length=100)
    parent = models.ForeignKey('self', null=True, blank=True, on_delete=models.CASCADE)
    is_deleted = models.BooleanField(default=False)

class Product(models.Model):
    name = models.CharField(max_length=100)
    brand = models.CharField(max_length=100)
    description = models.TextField()
    stock = models.PositiveIntegerField()
    price = models.IntegerField(default=0)
    discount = models.IntegerField(null=True, blank=True, default=0,
                                   validators=[MinValueValidator(0), MaxValueValidator(99)])
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True)
    is_deleted = models.BooleanField(default=False)

class Discount(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    percent = models.DecimalField(max_digits=5, decimal_places=2, null=True)
    fixed_amount = models.DecimalField(max_digits=10, decimal_places=2, null=True)
    max_discount = models.DecimalField(max_digits=10, decimal_places=2, null=True)
    expires_at = models.DateTimeField(default=lambda: now() + timedelta(minutes=2))
    is_deleted = models.BooleanField(default=False)

class Coupon(models.Model):
    code = models.CharField(max_length=50, unique=True)
    discount = models.DecimalField(max_digits=10, decimal_places=2)
    expires_at = models.DateTimeField(default=lambda: now() + timedelta(minutes=2))
    # is_deleted = models.BooleanField(default=False)