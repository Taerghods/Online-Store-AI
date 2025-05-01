# DELETE FROM django_migrations WHERE app = 'orders';
from django.utils.translation import gettext_lazy as _
from rest_framework.exceptions import ValidationError
from django.db import models, transaction
from accounts.models import *
from products.models import *
from core.models import *


class DiscountCode(TimeMixin):
    code = models.CharField(max_length=20, unique=True, verbose_name=_("کد تخفیف"))
    discount = models.DecimalField(max_digits=3, decimal_places=0, null=True, blank=True, default=0, validators=[MinValueValidator(0), MaxValueValidator(99)], verbose_name=_("درصد تخفیف"))
    max_discount = models.IntegerField(null=True, blank=True, verbose_name=_("حداکثر تخفیف"))
    expires_at = models.DateTimeField(blank=True, null=True, verbose_name=_("انقضا"))
    is_active = models.BooleanField(default=True, verbose_name=_("فعال"))

    def save(self, *args, **kwargs):
        if not self.expires_at:
            self.expires_at = now() + timedelta(days=3)
        super().save(*args, **kwargs)

    def is_valid(self):
        return self.is_active and not self.is_deleted and now() <= self.expires_at

    def __str__(self):
        return f"{self.code} - {self.discount}%"


class Cart(TimeMixin):
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, null=True, blank=True,related_name='carts', verbose_name=_('کاربر'))
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='cart_items', verbose_name=_("محصول"))
    quantity = models.PositiveIntegerField(default=1, verbose_name=_("تعداد"), validators=[MinValueValidator(1)],)

    class Meta:
        db_table = 'orders_cart'
        verbose_name = _("سبد خرید")
        verbose_name_plural = _("سبدهای خرید")
        indexes = [models.Index(fields=['user', 'product']),]

    def clean(self):
        if self.quantity > self.product.stock_remaining:
            raise ValidationError(_("موجودی محصول کافی نیست. موجودی: %(stock)s") % {'stock': self.product.stock_remaining})

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)

    @property
    def total_price(self):
        if not self.product or self.product.price is None or self.quantity <= 0:
            raise ValidationError(_("محصول یا تعداد نامعتبر است"))

        try:
            discount_obj = Discount.objects.filter(product=self.product, is_active=True).latest('created_at')
            discount_percent = discount_obj.discount if discount_obj.is_valid() else 0
        except Discount.DoesNotExist:
            discount_percent = 0

        price = self.product.price
        discounted_price = price * (1 - discount_percent / 100)
        return discounted_price * self.quantity

    def __str__(self):
        return f"{self.product.name} {self.quantity}"


class Order(TimeMixin):
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, verbose_name=_("کاربر"))
    status_buy = models.CharField(max_length=20, choices=[('pending', 'در انتظار'), ('shipped', 'ارسال شده'), ('delivered', 'تحویل شده')], default='pending', verbose_name=_("وضعیت خرید"))
    status_payment = models.CharField(max_length=20, choices=[('Paid', 'پرداخت شد'), ('Not_Paid', 'پرداخت نشد')], default='Not_Paid', verbose_name=_("وضعیت پرداخت"))

    #snapChat
    snapping_province = models.CharField(max_length=255, null=True, blank=True)
    snapping_city = models.CharField(max_length=255, null=True, blank=True)
    snapping_province = models.CharField(max_length=255, null=True, blank=True)
    snapping_zip_code = models.CharField(max_length=255, null=True, blank=True)

    def __str__(self):
        return f"Order {self.id} - {self.user.username}"


class OrderItem(TimeMixin):
    order = models.ForeignKey('Order', on_delete=models.CASCADE, verbose_name=_("سفارش"))
    product = models.ForeignKey('products.Product', on_delete=models.CASCADE, verbose_name=_("محصول"))
    quantity = models.PositiveIntegerField(default=1, verbose_name=_("تعداد"))
    discounted_price = models.PositiveIntegerField(default=0, verbose_name=_("قیمت پس از تخفیف"))

    class Meta:
        unique_together = ('order', 'product')

    def calculate_discounted_price(self):
        try:
            # انتخاب جدیدترین تخفیف معتبر
            discount_obj = Discount.objects.filter(product=self.product, is_active=True).latest('created_at')
            discount_percent = discount_obj.discount if discount_obj.is_valid() else 0
        except Discount.DoesNotExist:
            discount_percent = 0

        price = self.product.price
        discounted_price = price * (1 - discount_percent / 100)
        return discounted_price * self.quantity


    def save(self, *args, **kwargs):
        with transaction.atomic():          #تمام عملیات داخل این بلوک به صورت یک تراکنش واحد اجرا میشوند و با خطا لغو میشوند
            # قفل کردن محصول برای جلوگیری از مشکلات هم‌زمانی ( قفل‌های دیتابیس (select_for_update)
            product = Product.objects.select_for_update().get(id=self.product.id)

            # محاسبه تغییر در تعداد
            delta_quantity = self.quantity
            if self.pk:     #اگر مجصول جدید باشد
                old = OrderItem.objects.get(pk=self.pk)
                delta_quantity = self.quantity - old.quantity

            # بررسی موجودی
            if delta_quantity > product.stock_remaining:
                raise ValidationError(
                    f"The stock of product {self.product.name} is insufficient. Available stock: {product.stock_remaining}")

            # به‌روزرسانی موجودی
            product.stock_remaining -= delta_quantity
            product.save()

            # محاسبه و ذخیره قیمت با تخفیف
            self.discounted_price = self.calculate_discounted_price()
            super().save(*args, **kwargs)


    def delete(self, *args, **kwargs):
        """حذف آیتم سفارش و بازگرداندن موجودی."""
        with transaction.atomic():
            product = Product.objects.select_for_update().get(id=self.product.id)
            product.stock_remaining += self.quantity
            product.save()
            super().delete(*args, **kwargs)

    def __str__(self):
        return f"{self.product.name} {self.quantity}"


class Receipt(TimeMixin):
    order = models.OneToOneField(Order, on_delete=models.CASCADE, verbose_name=_("سفارش"))
    discount_code = models.OneToOneField(DiscountCode, related_name='receipt_set' , null=True, blank=True, on_delete=models.SET_NULL, verbose_name=_("کد تخفیف"))
    total_price = models.PositiveIntegerField(default=0, verbose_name=_("قیمت کل"))
    final_price = models.PositiveIntegerField(default=0, verbose_name=_("قیمت نهایی با تخفیف"))

    def calculate_total_price(self):
        return sum(i.discounted_price for i in self.order.orderitem_set.all()) if self.order.orderitem_set.exists() else 0


    def calculate_final_price_with_discount(self):
        total_price = self.total_price
        discount_percent = 0
        if self.discount_code and self.discount_code.is_valid():
            discount_percent = self.discount_code.discount

        if discount_percent != 0:
            discount_amount = total_price * (discount_percent / 100)
            if self.discount_code.max_discount:
                discount_amount = min(discount_amount, self.discount_code.max_discount)
            return total_price - discount_amount
        return total_price


    def save(self, *args, **kwargs):
        self.total_price = self.calculate_total_price()
        self.final_price = self.calculate_final_price_with_discount()
        super().save(*args, **kwargs)


    def __str__(self):
        return f"Receipt for Order {self.order.id} - Total: {self.total_price}"