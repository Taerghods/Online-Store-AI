from django.conf import settings
# DELETE FROM django_migrations WHERE app = 'orders';
from datetime import timedelta
from django.utils import timezone
from django.core.validators import MinValueValidator, MaxValueValidator
from django.utils.timezone import now
from django.utils.translation import gettext_lazy as _
from rest_framework.exceptions import ValidationError
from django.db import models, transaction
from django.db.models import F
from accounts.models import CustomUser
from products.models import Product, Discount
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
        unique_together = ('user', 'product')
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
    status_buy = models.CharField(max_length=20, choices=[('pending', 'در انتظار'), ('processing', 'در حال پردازش'), ('shipped', 'ارسال شده'), ('delivered', 'تحویل شده'), ('cancelled', 'لغو شده')], default='pending', verbose_name=_("وضعیت خرید"))
    status_payment = models.CharField(max_length=20, choices=[('Paid', 'پرداخت شد'), ('Not_Paid', 'پرداخت نشد')], default='Not_Paid', verbose_name=_("وضعیت پرداخت"))
    snapping_province = models.CharField(max_length=255, null=True, blank=True)
    snapping_city = models.CharField(max_length=255, null=True, blank=True)
    snapping_street = models.CharField(max_length=255, null=True, blank=True)
    snapping_zip_code = models.CharField(max_length=255, null=True, blank=True)
    snapping_latitude = models.DecimalField(
        max_digits=9, decimal_places=6, null=True, blank=True,
        validators=[MinValueValidator(-90), MaxValueValidator(90)],
        verbose_name=_("عرض جغرافیایی مقصد"),
    )
    snapping_longitude = models.DecimalField(
        max_digits=9, decimal_places=6, null=True, blank=True,
        validators=[MinValueValidator(-180), MaxValueValidator(180)],
        verbose_name=_("طول جغرافیایی مقصد"),
    )
    idempotency_key = models.CharField(max_length=64, null=True, blank=True)
    idempotency_request_hash = models.CharField(max_length=64, null=True, blank=True)
    stock_released_at = models.DateTimeField(null=True, blank=True, verbose_name=_("زمان آزادسازی موجودی"))

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "idempotency_key"],
                name="unique_order_idempotency_per_user",
            ),
        ]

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
        """
        Adjust inventory atomically when an order item is created or its
        quantity changes. Product changes after creation are deliberately
        rejected: moving an item between products must be an explicit
        inventory operation.
        """
        with transaction.atomic():
            old = None
            if self.pk:
                old = OrderItem.objects.select_for_update().get(pk=self.pk)
                if old.product_id != self.product_id:
                    raise ValidationError(
                        "Changing the product of an existing order item is not supported."
                    )
                delta_quantity = self.quantity - old.quantity
            else:
                delta_quantity = self.quantity

            product = Product.objects.select_for_update().get(pk=self.product_id)

            if delta_quantity > 0:
                updated = Product.objects.filter(
                    pk=product.pk,
                    stock_remaining__gte=delta_quantity,
                ).update(stock_remaining=F("stock_remaining") - delta_quantity)
                if updated != 1:
                    raise ValidationError(
                        f"The stock of product {product.name} is insufficient."
                    )
            elif delta_quantity < 0:
                Product.objects.filter(pk=product.pk).update(
                    stock_remaining=F("stock_remaining") + (-delta_quantity)
                )

            self.discounted_price = self.calculate_discounted_price()
            super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        with transaction.atomic():
            item = OrderItem.objects.select_for_update().get(pk=self.pk)
            Product.objects.select_for_update().get(pk=item.product_id)
            Product.objects.filter(pk=item.product_id).update(
                stock_remaining=F("stock_remaining") + item.quantity
            )
            return super().delete(*args, **kwargs)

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


class Payment(TimeMixin):
    STATUS_PENDING = "pending"
    STATUS_VERIFYING = "verifying"
    STATUS_PAID = "paid"
    STATUS_FAILED = "failed"

    STATUS_CHOICES = [
        (STATUS_PENDING, _("در انتظار پرداخت")),
        (STATUS_VERIFYING, _("در حال تأیید پرداخت")),
        (STATUS_PAID, _("پرداخت موفق")),
        (STATUS_FAILED, _("پرداخت ناموفق")),
    ]

    order = models.ForeignKey(
        Order,
        on_delete=models.PROTECT,
        related_name="payments",
        verbose_name=_("سفارش"),
    )
    amount_toman = models.PositiveBigIntegerField(
        verbose_name=_("مبلغ به تومان")
    )
    amount_rial = models.PositiveBigIntegerField(
        verbose_name=_("مبلغ به ریال")
    )
    authority = models.CharField(
        max_length=64,
        unique=True,
        null=True,
        blank=True,
        db_index=True,
    )
    ref_id = models.CharField(max_length=64, blank=True, default="")
    status = models.CharField(
        max_length=12,
        choices=STATUS_CHOICES,
        default=STATUS_PENDING,
        db_index=True,
    )
    gateway_code = models.IntegerField(null=True, blank=True)
    gateway_message = models.CharField(max_length=255, blank=True, default="")
    verification_started_at = models.DateTimeField(null=True, blank=True, verbose_name=_("زمان شروع تأیید پرداخت"))

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["order", "status"]),
        ]

    def __str__(self):
        return f"Payment {self.pk} - Order {self.order_id} - {self.status}"

class OrderStatusHistory(models.Model):
    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name="status_history",
        verbose_name=_("سفارش"),
    )
    from_status = models.CharField(max_length=20, verbose_name=_("وضعیت قبلی"))
    to_status = models.CharField(max_length=20, verbose_name=_("وضعیت جدید"))
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="order_status_changes",
        verbose_name=_("تغییردهنده"),
    )
    changed_at = models.DateTimeField(default=timezone.now, db_index=True)
    note = models.CharField(max_length=500, blank=True, verbose_name=_("توضیحات"))

    class Meta:
        ordering = ("-changed_at", "-id")
        verbose_name = _("تاریخچه وضعیت سفارش")
        verbose_name_plural = _("تاریخچه وضعیت سفارش‌ها")

    def __str__(self):
        return f"Order #{self.order_id}: {self.from_status} → {self.to_status}"


class Shipment(TimeMixin):
    order = models.OneToOneField(
        Order,
        on_delete=models.CASCADE,
        related_name="shipment",
        verbose_name=_("سفارش"),
    )
    carrier = models.CharField(max_length=100, verbose_name=_("شرکت حمل‌ونقل"))
    tracking_number = models.CharField(max_length=120, verbose_name=_("کد رهگیری"))
    note = models.CharField(max_length=500, blank=True, verbose_name=_("توضیحات ارسال"))
    shipped_at = models.DateTimeField(null=True, blank=True, verbose_name=_("زمان ارسال"))
    delivered_at = models.DateTimeField(null=True, blank=True, verbose_name=_("زمان تحویل"))

    class Meta:
        verbose_name = _("اطلاعات ارسال")
        verbose_name_plural = _("اطلاعات ارسال سفارش‌ها")

    def __str__(self):
        return f"Shipment for order #{self.order_id} - {self.tracking_number}"
