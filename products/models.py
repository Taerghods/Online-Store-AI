from datetime import timedelta
from django.utils.timezone import now
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models
from django.utils.translation import gettext_lazy as _
from core.models import TimeMixin


class Category(TimeMixin):
    name = models.CharField(_('name'), max_length=100)
    parent = models.ForeignKey('self', null=True, blank=True, on_delete=models.CASCADE, related_name='children')
    is_deleted = models.BooleanField(_('deleted'), default=False)


class Product(TimeMixin):
    name = models.CharField(_('name'), max_length=100)
    brand = models.CharField(_('brand'), max_length=100)
    description = models.TextField(_('description'))
    stock = models.PositiveIntegerField(_('stock'))
    price = models.DecimalField(_('price'),default=0)
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True)
    is_deleted = models.BooleanField(_('deleted'), default=False)

    def __str__(self):
        return f"{self.name} ({self.brand})"


class Discount(TimeMixin):
    product = models.OneToOneField(Product, on_delete=models.CASCADE)
    percent = models.DecimalField(_('percent'),null=True, blank=True, default=0,
                                   validators=[MinValueValidator(0), MaxValueValidator(99)])
    expires_at = models.DateTimeField(_('expires_at'),default=lambda: now() + timedelta(days=30))
    is_deleted = models.BooleanField(_('deleted'), default=False)

    def __str__(self):
        return f"Discount for {self.product.name}"


class Discount_code(TimeMixin):
    code = models.CharField(_('code'), max_length=50, unique=True)
    discount = models.DecimalField(_('discount'), max_digits=10, decimal_places=2)
    expires_at = models.DateTimeField(_('expires_at'), default=lambda: now() + timedelta(minutes=2))
    is_deleted = models.BooleanField(_('deleted'), default=False)

    def __str__(self):
        return self.code