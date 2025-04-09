from django.contrib.contenttypes.fields import GenericRelation
from datetime import timedelta
from django.utils.timezone import now
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models
from core.models import TimeMixin
from interaction.models import Like


class Category(TimeMixin):
    name = models.CharField(max_length=255)
    parent = models.ForeignKey("self", on_delete=models.SET_NULL, blank=True, null=True)
    slug = models.SlugField(max_length=255, unique=True, allow_unicode=True, blank=True, null=True)
    is_sub_category = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.name}"


class Product(TimeMixin):
    name = models.CharField(max_length=255)
    brand = models.CharField(max_length=255)
    stock = models.PositiveIntegerField()
    stock_remaining = models.PositiveIntegerField()
    price = models.IntegerField()
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True)
    likes = GenericRelation(Like)

    def save(self, *args, **kwargs):
        if self.pk is None or self.stock_remaining == 0:
            self.stock_remaining = self.stock

        super().save(*args, **kwargs)


    def __str__(self):
        return f"{self.name} ({self.brand})"


class Image(TimeMixin):
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    product_image = models.ImageField(upload_to='image_product')


class Discount(TimeMixin):
    product = models.OneToOneField(Product, on_delete=models.CASCADE)
    discount = models.DecimalField(max_digits=3, decimal_places=0, null=True, blank=True, default=0, validators=[MinValueValidator(0), MaxValueValidator(99)])
    expires_at = models.DateTimeField(blank=True, null=True)

    def save(self, *args, **kwargs):
        if not self.expires_at:
            self.expires_at = now() + timedelta(days=30)
        super().save(*args, **kwargs)


    def is_valid(self):
        return not self.is_deleted and now() <= self.expires_at


    def __str__(self):
        return f"Discount for {self.product.name}"