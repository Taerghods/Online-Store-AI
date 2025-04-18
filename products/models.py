from django.utils.translation import gettext_lazy as _    # , verbose_name=_("name")
from datetime import timedelta
from django.utils.timezone import now
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models
from core.models import TimeMixin


class Category(models.Model):
    name = models.CharField(max_length=255)
    parent = models.ForeignKey("self", on_delete=models.SET_NULL, blank=True, null=True)
    slug = models.SlugField(max_length=255, unique=True, allow_unicode=True, blank=True, null=True)
    is_sub_category = models.BooleanField(default=False)

    def get_product_count(self):
        return self.product_set.filter(is_deleted=False).count()

    def __str__(self):
        return f"{self.name}"


class Product(TimeMixin):
    name = models.CharField(max_length=255, verbose_name=_("نام"))
    brand = models.CharField(max_length=255, verbose_name=_("برند"))
    stock = models.PositiveIntegerField(verbose_name=_("موجودی کل"))
    stock_remaining = models.PositiveIntegerField(verbose_name=_("موجودی مانده"))
    price = models.IntegerField(verbose_name=_("قیمت"))
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, verbose_name=_("دسته بندی"))

    def save(self, *args, **kwargs):
        if self.pk is None or self.stock_remaining == 0:
            self.stock_remaining = self.stock
        super().save(*args, **kwargs)

    def get_discounted_price(self):
        if self.discount and self.discount.is_valid():
            discount_amount = (self.price * self.discount.discount) / 100
            return int(self.price - discount_amount)
        return self.price

    def __str__(self):
        return f"{self.name} ({self.brand})"


class Image(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, verbose_name=_("محصول"))
    product_image = models.ImageField(upload_to='image_product', verbose_name=_("عکس های محصول"))


class Discount(TimeMixin):
    product = models.OneToOneField(Product, on_delete=models.CASCADE, verbose_name=_("محصول"))
    discount = models.DecimalField(max_digits=3, decimal_places=0, null=True, blank=True, default=0, validators=[MinValueValidator(0), MaxValueValidator(99)], verbose_name=_("درصد تخفیف"))
    expires_at = models.DateTimeField(blank=True, null=True, verbose_name=_("انقضا"))
    is_active = models.BooleanField(default=True, verbose_name=_("فعال"))

    def save(self, *args, **kwargs):
        if not self.expires_at:
            self.expires_at = now() + timedelta(days=30)
        super().save(*args, **kwargs)


    def is_valid(self):
        return self.is_active and not self.is_deleted and now() <= self.expires_at


    def __str__(self):
        return f"Discount for {self.product.name}"