from django.utils.translation import gettext_lazy as _    # , verbose_name=_("name")
from datetime import timedelta
from django.utils.timezone import now
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models, transaction
from core.models import TimeMixin


class Category(TimeMixin):
    class Meta:
        verbose_name = "دسته‌بندی"
        verbose_name_plural = "دسته‌بندی‌ها"
        ordering = ['name']

    name = models.CharField(max_length=255, verbose_name="نام دسته‌بندی")
    parent = models.ForeignKey("self", on_delete=models.SET_NULL, blank=True, null=True, verbose_name="دسته‌بندی والد")
    slug = models.SlugField(max_length=255, unique=True, allow_unicode=True, blank=True, null=True, verbose_name="اسلاگ")
    is_sub_category = models.BooleanField(default=False, verbose_name="آیا زیردسته است؟")

    def save(self, *args, **kwargs):
        # تنظیم خودکار is_sub_category بر اساس parent
        self.is_sub_category = self.parent is not None
        super().save(*args, **kwargs)

    def get_product_count(self):
        # شمارش محصولات دسته‌بندی و زیرمجموعه‌ها
        category_ids = self.get_all_subcategories().values_list('id', flat=True)
        return Product.objects.filter(category__id__in=category_ids, is_deleted=False).count()

    def get_all_subcategories(self):
        # دریافت تمام زیرمجموعه‌ها به صورت بازگشتی
        subcategories = Category.objects.filter(parent=self)
        result = [self]
        for subcategory in subcategories:
            result.extend(subcategory.get_all_subcategories())
        return Category.objects.filter(id__in=[cat.id for cat in result])

    def __str__(self):
        return f"{self.name}"


class Product(TimeMixin):
    class Meta:
        verbose_name = "محصول"
        verbose_name_plural = "محصولات"
        ordering = ['name']

    name = models.CharField(max_length=255, verbose_name=_("نام"))
    brand = models.CharField(max_length=255, verbose_name=_("برند"))
    stock = models.PositiveIntegerField(verbose_name=_("موجودی کل"))
    stock_remaining = models.PositiveIntegerField(verbose_name=_("موجودی مانده"))
    price = models.IntegerField(verbose_name=_("قیمت"))
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, verbose_name=_("دسته بندی"))

    def save(self, *args, **kwargs):
        # Initialize available stock only when the product is first created.
        # A legitimate zero balance must never be reset to the original stock.
        if self.pk is None:
            self.stock_remaining = self.stock
        super().save(*args, **kwargs)

    def get_discounted_price(self):
        discount = Discount.objects.filter(product_id=self.pk).first()
        if discount and discount.is_valid():
            discount_amount = (self.price * discount.discount) / 100
            return int(self.price - discount_amount)
        return self.price

    def __str__(self):
        return f"{self.name} ({self.brand})"


class Image(TimeMixin):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, verbose_name=_("محصول"))
    product_image = models.ImageField(upload_to='image_product', verbose_name=_("عکس های محصول"))


class Discount(TimeMixin):
    class Meta:
        verbose_name = "تخفیف"
        verbose_name_plural = "تخفیف"

    product = models.OneToOneField(Product, on_delete=models.CASCADE, verbose_name=_("محصول"))
    discount = models.DecimalField(max_digits=3, decimal_places=0, null=True, blank=True, default=0, validators=[MinValueValidator(0), MaxValueValidator(99)], verbose_name=_("درصد تخفیف"))
    expires_at = models.DateTimeField(blank=True, null=True, verbose_name=_("انقضا"))
    is_active = models.BooleanField(default=True, verbose_name=_("فعال"))

    def save(self, *args, **kwargs):
        if not self.expires_at:
            self.expires_at = now() + timedelta(days=30)

        # Checkout locks Product before reading its effective price. Locking
        # the same row here serializes discount changes with price snapshots.
        with transaction.atomic():
            Product.objects.select_for_update().get(pk=self.product_id)
            super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        with transaction.atomic():
            Product.objects.select_for_update().get(pk=self.product_id)
            return super().delete(*args, **kwargs)


    def is_valid(self):
        return self.is_active and not self.is_deleted and now() <= self.expires_at


    def __str__(self):
        return f"Discount for {self.product.name}"