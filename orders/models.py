from django.conf import settings
# DELETE FROM django_migrations WHERE app = 'orders';
from datetime import timedelta
import uuid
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
    max_uses = models.PositiveIntegerField(null=True, blank=True, verbose_name=_("سقف مصرف کل"))
    max_uses_per_user = models.PositiveIntegerField(null=True, blank=True, verbose_name=_("سقف مصرف هر کاربر"))
    min_order_amount = models.PositiveIntegerField(default=0, validators=[MinValueValidator(0)], verbose_name=_("حداقل مبلغ سفارش"))
    expires_at = models.DateTimeField(blank=True, null=True, verbose_name=_("انقضا"))
    is_active = models.BooleanField(default=True, verbose_name=_("فعال"))
    assigned_users = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        blank=True,
        related_name="assigned_discount_codes",
        limit_choices_to={"role": "customer"},
        verbose_name=_("مشتریان مجاز"),
    )

    def save(self, *args, **kwargs):
        if not self.expires_at:
            self.expires_at = now() + timedelta(days=3)
        super().save(*args, **kwargs)

    def is_valid(self):
        return (
            self.is_active
            and not self.is_deleted
            and self.expires_at is not None
            and now() <= self.expires_at
        )

    def is_valid_for_user(self, user):
        if not self.is_valid():
            return False

        if (
            not user
            or not user.is_authenticated
            or not user.is_active
            or user.role != "customer"
        ):
            return False

        assigned_users = self.assigned_users.all()
        if not assigned_users.exists():
            return True

        return assigned_users.filter(pk=user.pk).exists()

    @property
    def usage_count(self):
        return self.receipt_set.exclude(order__status_buy="cancelled").count()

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
        if self.quantity < 1:
            raise ValidationError(_("تعداد باید حداقل یک باشد."))

    def save(self, *args, **kwargs):
        with transaction.atomic():
            product = Product.objects.select_for_update().get(pk=self.product_id)
            if self.quantity > product.stock_remaining:
                raise ValidationError(
                    _("موجودی محصول کافی نیست. موجودی: %(stock)s")
                    % {"stock": product.stock_remaining}
                )
            self.product = product
            self.clean()
            super().save(*args, **kwargs)

    @property
    def total_price(self):
        if not self.product or self.product.price is None or self.quantity <= 0:
            raise ValidationError(_("محصول یا تعداد نامعتبر است"))

        return self.product.get_discounted_price() * self.quantity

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


class OrderItemQuerySet(models.QuerySet):
    INVENTORY_FIELDS = {
        "order", "order_id", "product", "product_id", "quantity",
        "unit_price", "discounted_price",
    }

    def update(self, **kwargs):
        if self.INVENTORY_FIELDS.intersection(kwargs):
            raise ValidationError(
                "تغییر مستقیم اقلام سفارش مجاز نیست؛ از save یا سرویس استفاده کنید."
            )
        return super().update(**kwargs)

    def bulk_create(self, objs, **kwargs):
        raise ValidationError(
            "ایجاد گروهی اقلام سفارش مجاز نیست؛ هر قلم باید موجودی را رزرو کند."
        )

    def delete(self):
        # QuerySet.delete() bypasses model.delete(); route explicit bulk deletes
        # through the same inventory-safe operation as single-row deletes.
        deleted_count = 0
        deleted_by_model = {}
        with transaction.atomic():
            items = list(
                self.select_related("order", "product")
                .order_by("order_id", "product_id", "pk")
            )
            for item in items:
                count, details = item.delete()
                deleted_count += count
                for model_label, model_count in details.items():
                    deleted_by_model[model_label] = (
                        deleted_by_model.get(model_label, 0) + model_count
                    )
        return deleted_count, deleted_by_model


class OrderItem(TimeMixin):
    order = models.ForeignKey('Order', on_delete=models.CASCADE, verbose_name=_("سفارش"))
    product = models.ForeignKey('products.Product', on_delete=models.CASCADE, verbose_name=_("محصول"))
    quantity = models.PositiveIntegerField(default=1, verbose_name=_("تعداد"))
    unit_price = models.PositiveBigIntegerField(
        default=0,
        verbose_name=_("قیمت واحد ثبت‌شده در زمان سفارش"),
    )
    discounted_price = models.PositiveBigIntegerField(
        default=0,
        verbose_name=_("مبلغ کل قلم پس از تخفیف"),
    )

    objects = OrderItemQuerySet.as_manager()

    class Meta:
        unique_together = ('order', 'product')

    def calculate_discounted_price(self):
        return self.product.get_discounted_price() * self.quantity


    def save(self, *args, **kwargs):
        """
        Adjust inventory atomically when an order item is created or its
        quantity changes. Product changes after creation are deliberately
        rejected: moving an item between products must be an explicit
        inventory operation.
        """
        if self.quantity <= 0:
            raise ValidationError("تعداد قلم سفارش باید مثبت باشد.")

        with transaction.atomic():
            old = None
            update_fields = kwargs.get("update_fields")
            quantity_is_being_saved = (
                update_fields is None or "quantity" in update_fields
            )
            if self.pk:
                old = OrderItem.objects.select_for_update().get(pk=self.pk)
                if old.product_id != self.product_id:
                    raise ValidationError(
                        "Changing the product of an existing order item is not supported."
                    )
                if not quantity_is_being_saved:
                    self.quantity = old.quantity

            order = Order.objects.select_for_update().get(pk=self.order_id)
            if Receipt.objects.filter(order_id=order.pk).exists():
                raise ValidationError(
                    "اقلام سفارش پس از صدور رسید قابل تغییر یا حذف نیستند."
                )
            if order.stock_released_at is not None:
                raise ValidationError(
                    "اقلام سفارش پس از آزادسازی موجودی قابل تغییر نیستند."
                )
            if order.status_buy != "pending" or order.status_payment == "Paid":
                raise ValidationError(
                    "اقلام فقط در سفارشِ در انتظار و پیش از پرداخت قابل تغییر هستند."
                )

            if self.pk:
                delta_quantity = self.quantity - old.quantity
            else:
                delta_quantity = self.quantity

            from orders.services.inventory import adjust_reserved_stock

            product = adjust_reserved_stock(
                product_id=self.product_id,
                delta_quantity=delta_quantity,
                order_id=order.pk,
                reference=f"order_item:{self.pk or 'new'}",
            )
            self.product = product

            if old is None:
                # Persist the unit price at checkout. Future product price or
                # discount changes must not rewrite this order's history.
                self.unit_price = product.get_discounted_price()
            else:
                # Never reconstruct a historical unit price by integer
                # division: that can silently lose fractional remainder.
                self.unit_price = old.unit_price
                if self.unit_price == 0 and old.discounted_price > 0:
                    if self.quantity != old.quantity:
                        raise ValidationError(
                            "قیمت واحد تاریخی این قلم ثبت نشده است؛ تغییر تعداد برای جلوگیری از خطای قیمت مجاز نیست."
                        )
                    self.discounted_price = old.discounted_price
                else:
                    self.discounted_price = self.unit_price * self.quantity

            if old is None:
                self.discounted_price = self.unit_price * self.quantity

            update_fields = kwargs.get("update_fields")
            if update_fields is not None:
                kwargs["update_fields"] = set(update_fields) | {
                    "unit_price", "discounted_price"
                }

            super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        with transaction.atomic():
            item = OrderItem.objects.select_for_update().get(pk=self.pk)
            order = Order.objects.select_for_update().get(pk=item.order_id)

            if Receipt.objects.filter(order_id=order.pk).exists():
                raise ValidationError(
                    "اقلام سفارش پس از صدور رسید قابل تغییر یا حذف نیستند."
                )

            if order.stock_released_at is not None:
                raise ValidationError(
                    "اقلام سفارش پس از آزادسازی موجودی قابل حذف نیستند."
                )

            from orders.services.inventory import release_stock

            release_stock(
                item.product_id, item.quantity,
                order_id=order.pk, reference=f"order_item:{item.pk}:delete",
            )
            return super().delete(*args, **kwargs)

    def __str__(self):
        return f"{self.product.name} {self.quantity}"


class ImmutableInventoryQuerySet(models.QuerySet):
    def update(self, **kwargs):
        # Django's deletion collector must be allowed to SET_NULL the optional
        # order FK when an order is deleted; all ledger facts remain unchanged.
        if kwargs == {"order": None}:
            return super().update(**kwargs)
        raise ValidationError("Inventory ledger entries are immutable.")

    def delete(self):
        raise ValidationError("Inventory ledger entries cannot be deleted.")


class InventoryTransaction(models.Model):
    """Immutable audit record for every change to Product.stock_remaining.

    quantity_delta follows stock_remaining semantics: negative values reserve
    stock; positive values release/restock stock.
    """
    objects = ImmutableInventoryQuerySet.as_manager()
    TYPE_RESERVATION = "reservation"
    TYPE_RESERVATION_RELEASE = "reservation_release"
    TYPE_RETURN = "return"
    TYPE_ADJUSTMENT = "adjustment"

    TYPE_CHOICES = [
        (TYPE_RESERVATION, "Reservation"),
        (TYPE_RESERVATION_RELEASE, "Reservation release"),
        (TYPE_RETURN, "Customer return"),
        (TYPE_ADJUSTMENT, "Manual adjustment"),
    ]

    product = models.ForeignKey(
        Product, on_delete=models.PROTECT, related_name="inventory_transactions"
    )
    order = models.ForeignKey(
        Order, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="inventory_transactions",
    )
    quantity_delta = models.BigIntegerField()
    balance_after = models.PositiveIntegerField()
    transaction_type = models.CharField(max_length=32, choices=TYPE_CHOICES)
    reference = models.CharField(max_length=100, blank=True, default="")
    idempotency_key = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["created_at", "pk"]
        indexes = [
            models.Index(
                fields=["product", "created_at"],
                name="invtrans_prod_created_idx",
            ),
            models.Index(
                fields=["order", "created_at"],
                name="invtrans_order_created_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=~models.Q(quantity_delta=0),
                name="inventory_transaction_nonzero_delta",
            ),
        ]

    def save(self, *args, **kwargs):
        if self.pk:
            raise ValidationError("Inventory ledger entries are immutable.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Inventory ledger entries cannot be deleted.")


class OutboxEvent(models.Model):
    STATUS_PENDING = "pending"
    STATUS_PROCESSING = "processing"
    STATUS_PUBLISHED = "published"
    STATUS_FAILED = "failed"

    STATUS_CHOICES = [
        (STATUS_PENDING, "Pending"),
        (STATUS_PROCESSING, "Processing"),
        (STATUS_PUBLISHED, "Published"),
        (STATUS_FAILED, "Failed"),
    ]

    event_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    event_type = models.CharField(max_length=100, db_index=True)
    aggregate_type = models.CharField(max_length=50, default="order")
    aggregate_id = models.PositiveBigIntegerField(db_index=True)
    payload = models.JSONField(default=dict)
    status = models.CharField(
        max_length=16, choices=STATUS_CHOICES, default=STATUS_PENDING, db_index=True
    )
    attempts = models.PositiveIntegerField(default=0)
    available_at = models.DateTimeField(default=timezone.now, db_index=True)
    locked_at = models.DateTimeField(null=True, blank=True)
    published_at = models.DateTimeField(null=True, blank=True)
    last_error = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["created_at", "pk"]
        indexes = [
            models.Index(
                fields=["status", "available_at", "created_at"],
                name="outbox_status_available_idx",
            ),
            models.Index(
                fields=["aggregate_type", "aggregate_id", "created_at"],
                name="outbox_aggregate_created_idx",
            ),
        ]

    def __str__(self):
        return f"{self.event_type} [{self.status}] #{self.aggregate_id}"


class OutboxDelivery(models.Model):
    """Idempotency and retry state for one channel of an outbox event."""

    CHANNEL_EMAIL = "email"
    CHANNEL_SMS = "sms"
    CHANNEL_CHOICES = [(CHANNEL_EMAIL, "Email"), (CHANNEL_SMS, "SMS")]

    STATUS_PENDING = "pending"
    STATUS_QUEUED = "queued"
    STATUS_PROCESSING = "processing"
    STATUS_SENT = "sent"
    STATUS_SKIPPED = "skipped"
    STATUS_FAILED = "failed"
    STATUS_CHOICES = [
        (STATUS_PENDING, "Pending"),
        (STATUS_QUEUED, "Queued"),
        (STATUS_PROCESSING, "Processing"),
        (STATUS_SENT, "Sent"),
        (STATUS_SKIPPED, "Skipped"),
        (STATUS_FAILED, "Failed"),
    ]

    event = models.ForeignKey(
        OutboxEvent, on_delete=models.CASCADE, related_name="deliveries"
    )
    channel = models.CharField(max_length=10, choices=CHANNEL_CHOICES)
    status = models.CharField(
        max_length=12, choices=STATUS_CHOICES, default=STATUS_PENDING, db_index=True
    )
    attempts = models.PositiveIntegerField(default=0)
    available_at = models.DateTimeField(default=timezone.now, db_index=True)
    locked_at = models.DateTimeField(null=True, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    last_error = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["created_at", "pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["event", "channel"], name="uniq_outbox_event_channel"
            )
        ]
        indexes = [
            models.Index(
                fields=["status", "available_at", "created_at"],
                name="outbox_delivery_ready_idx",
            )
        ]

    def __str__(self):
        return f"{self.channel} delivery for {self.event.event_id} ({self.status})"


class Receipt(TimeMixin):
    order = models.OneToOneField(Order, on_delete=models.CASCADE, verbose_name=_("سفارش"))
    discount_code = models.ForeignKey(
        DiscountCode,
        related_name="receipt_set",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        verbose_name=_("کد تخفیف"),
    )
    total_price = models.PositiveIntegerField(default=0, verbose_name=_("قیمت کل"))
    discount_amount = models.PositiveIntegerField(
        null=True,
        blank=True,
        verbose_name=_("مبلغ تخفیف اعمال‌شده"),
    )
    final_price = models.PositiveIntegerField(default=0, verbose_name=_("قیمت نهایی با تخفیف"))

    def calculate_total_price(self):
        return sum(i.discounted_price for i in self.order.orderitem_set.all())

    def calculate_discount_amount(self):
        if not self.discount_code or not self.discount_code.is_valid():
            return 0

        from decimal import Decimal, ROUND_DOWN

        percent = Decimal(str(self.discount_code.discount or 0))
        amount = (
            Decimal(self.total_price) * percent / Decimal("100")
        ).quantize(Decimal("1"), rounding=ROUND_DOWN)

        max_discount = self.discount_code.max_discount
        if max_discount is not None:
            amount = min(amount, Decimal(max_discount))

        return max(0, int(amount))

    def calculate_final_price_with_discount(self):
        discount_amount = (
            self.discount_amount
            if self.discount_amount is not None
            else self.calculate_discount_amount()
        )
        return max(0, self.total_price - int(discount_amount))

    def save(self, *args, **kwargs):
        if self._state.adding:
            self.total_price = self.calculate_total_price()

            if self.discount_amount is None:
                self.discount_amount = self.calculate_discount_amount()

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
    paid_at = models.DateTimeField(null=True, blank=True, db_index=True, verbose_name=_("زمان پرداخت موفق"))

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


class ReturnRequest(TimeMixin):
    STATUS_PENDING = "pending"
    STATUS_APPROVED = "approved"
    STATUS_REJECTED = "rejected"
    STATUS_RECEIVED = "received"
    STATUS_COMPLETED = "completed"
    STATUS_CANCELLED = "cancelled"

    STATUS_CHOICES = [
        (STATUS_PENDING, _("در انتظار بررسی")),
        (STATUS_APPROVED, _("تأیید شده")),
        (STATUS_REJECTED, _("رد شده")),
        (STATUS_RECEIVED, _("کالای مرجوعی دریافت شده")),
        (STATUS_COMPLETED, _("تکمیل شده")),
        (STATUS_CANCELLED, _("لغو شده")),
    ]

    order = models.ForeignKey(
        Order,
        on_delete=models.PROTECT,
        related_name="return_requests",
        verbose_name=_("سفارش"),
    )
    reason = models.CharField(max_length=100, verbose_name=_("دلیل مرجوعی"))
    customer_note = models.TextField(blank=True, default="", verbose_name=_("توضیحات مشتری"))
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_PENDING,
        db_index=True,
        verbose_name=_("وضعیت"),
    )
    decision_note = models.TextField(blank=True, default="", verbose_name=_("توضیحات بررسی"))
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_return_requests",
        verbose_name=_("بررسی‌کننده"),
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    received_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="received_return_requests",
        verbose_name=_("تحویل‌گیرنده کالا"),
    )
    received_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["order", "status"]),
        ]
        verbose_name = _("درخواست مرجوعی")
        verbose_name_plural = _("درخواست‌های مرجوعی")

    def __str__(self):
        return f"Return #{self.pk} - Order #{self.order_id} - {self.status}"


class ReturnRequestItem(TimeMixin):
    return_request = models.ForeignKey(
        ReturnRequest,
        on_delete=models.CASCADE,
        related_name="items",
        verbose_name=_("درخواست مرجوعی"),
    )
    order_item = models.ForeignKey(
        OrderItem,
        on_delete=models.PROTECT,
        related_name="return_items",
        verbose_name=_("قلم سفارش"),
    )
    requested_quantity = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
        verbose_name=_("تعداد درخواستی"),
    )
    accepted_quantity = models.PositiveIntegerField(
        default=0,
        verbose_name=_("تعداد تأییدشده پس از دریافت"),
    )
    restocked_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name=_("زمان بازگشت به موجودی"),
    )

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["return_request", "order_item"],
                name="unique_return_request_order_item",
            ),
            models.CheckConstraint(
                condition=models.Q(accepted_quantity__lte=models.F("requested_quantity")),
                name="return_accepted_lte_requested",
            ),
        ]
        verbose_name = _("قلم مرجوعی")
        verbose_name_plural = _("اقلام مرجوعی")

    def __str__(self):
        return f"Order item #{self.order_item_id} - Qty {self.requested_quantity}"


class Refund(TimeMixin):
    STATUS_PENDING = "pending"
    STATUS_PROCESSING = "processing"
    STATUS_PAID = "paid"
    STATUS_FAILED = "failed"

    STATUS_CHOICES = [
        (STATUS_PENDING, _("در انتظار بازپرداخت")),
        (STATUS_PROCESSING, _("در حال پردازش")),
        (STATUS_PAID, _("بازپرداخت انجام شده")),
        (STATUS_FAILED, _("بازپرداخت ناموفق")),
    ]

    METHOD_MANUAL = "manual"
    METHOD_ZARINPAL = "zarinpal"

    METHOD_CHOICES = [
        (METHOD_MANUAL, _("واریز دستی")),
        (METHOD_ZARINPAL, _("زرین‌پال")),
    ]

    return_request = models.OneToOneField(
        ReturnRequest,
        on_delete=models.PROTECT,
        related_name="refund",
        verbose_name=_("درخواست مرجوعی"),
    )
    payment = models.ForeignKey(
        Payment,
        on_delete=models.PROTECT,
        related_name="refunds",
        verbose_name=_("پرداخت اصلی"),
    )
    amount_toman = models.PositiveBigIntegerField(verbose_name=_("مبلغ به تومان"))
    amount_rial = models.PositiveBigIntegerField(verbose_name=_("مبلغ به ریال"))
    method = models.CharField(
        max_length=20,
        choices=METHOD_CHOICES,
        default=METHOD_MANUAL,
        verbose_name=_("روش بازپرداخت"),
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_PENDING,
        db_index=True,
        verbose_name=_("وضعیت بازپرداخت"),
    )
    reference = models.CharField(
        max_length=100,
        blank=True,
        default="",
        verbose_name=_("شماره پیگیری"),
    )
    note = models.TextField(blank=True, default="", verbose_name=_("توضیحات"))
    processed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="processed_refunds",
        verbose_name=_("ثبت‌کننده بازپرداخت"),
    )
    processed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["payment", "status"]),
        ]
        verbose_name = _("بازپرداخت")
        verbose_name_plural = _("بازپرداخت‌ها")

    def __str__(self):
        return f"Refund #{self.pk} - {self.amount_toman} Toman - {self.status}"
