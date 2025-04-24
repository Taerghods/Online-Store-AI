from django.utils.translation import gettext_lazy as _
from rest_framework.exceptions import ValidationError
from accounts.models import *
from products.models import *
from core.models import *


class DiscountCode(TimeMixin):
    code = models.CharField(max_length=20, unique=True, verbose_name=_("کد تخفیف"))
    discount = models.DecimalField(max_digits=3, decimal_places=0, null=True, blank=True, default=0,
                                 validators=[MinValueValidator(0), MaxValueValidator(99)],
                                 verbose_name=_("درصد تخفیف"))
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


class CartItem(models.Model):
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, verbose_name=_("کاربر"))
    product = models.ForeignKey(Product, on_delete=models.CASCADE, verbose_name=_("محصول"))
    quantity = models.PositiveIntegerField(default=1, verbose_name=_("تعداد"))

    def __str__(self):
        return f"{self.product.name} {self.quantity}"


class Order(TimeMixin):
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, verbose_name=_("کاربر"))
    address = models.OneToOneField(Address, on_delete=models.CASCADE, verbose_name=_("آدرس"))
    status_buy = models.CharField(max_length=20, choices=[('pending', 'در انتظار'), ('shipped', 'ارسال شده'), ('delivered', 'تحویل شده')], default='pending', verbose_name=_("وضعیت خرید"))
    status_payment = models.CharField(max_length=20, choices=[('Paid', 'پرداخت شد'), ('Not_Paid', 'پرداخت نشد')], default='Not_Paid', verbose_name=_("وضعیت پرداخت"))
    created_at = models.DateTimeField(auto_now_add=True, verbose_name=_("تاریخ"))

    def __str__(self):
        return f"Order {self.id} - {self.user.username}"


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, verbose_name=_("سفارش"))
    product = models.ForeignKey(Product, on_delete=models.CASCADE, verbose_name=_("محصول"))
    quantity = models.PositiveIntegerField(default=1, verbose_name=_("تعداد"))
    price_with_discount = models.PositiveIntegerField(default=0, verbose_name=_("فیمت بعد از تخفیف"))
    created_at = models.DateTimeField(auto_now_add=True, verbose_name=_("تاریخ ایجاد"))

    class Meta:
        unique_together = ('order', 'product')


    def calculate_price_with_discount(self):
        try:
            discount_obj = Discount.objects.get(product=self.product)
            discount_percent = discount_obj.discount if discount_obj.is_valid() else 0
        except Discount.DoesNotExist:
            discount_percent = 0

        if discount_percent == 0:
            return self.product.price * self.quantity
        return (self.product.price - (self.product.price * (discount_percent / 100))) * self.quantity


    def save(self, *args, **kwargs):
        if self.pk:
            old = OrderItem.objects.get(pk=self.pk)
            delta_quantity = self.quantity - old.quantity
        else:
            delta_quantity = self.quantity

        if delta_quantity > self.product.stock_remaining:
            raise ValidationError(
                f"The stock of product {self.product.name} is insufficient. Available stock: {self.product.stock_remaining}")

        self.product.stock_remaining -= delta_quantity
        self.product.save()
        self.price_with_discount = self.calculate_price_with_discount()
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        self.product.stock_remaining += self.quantity
        self.product.save()
        super().delete(*args, **kwargs)

    def __str__(self):
        return f"{self.product.name} {self.quantity}"


class Receipt(TimeMixin):
    order = models.OneToOneField(Order, on_delete=models.CASCADE, verbose_name=_("سفارش"))
    discount_code = models.OneToOneField(DiscountCode, related_name='receipt_set' , null=True, blank=True, on_delete=models.SET_NULL, verbose_name=_("کد تخفیف"))
    total_price = models.PositiveIntegerField(default=0, verbose_name=_("قیمت کل"))
    final_price = models.PositiveIntegerField(default=0, verbose_name=_("قیمت نهایی با تخفیف"))

    def calculate_total_price(self):
        return sum(item.price_with_discount for item in self.order.orderitem_set.all())


    def calculate_final_price_with_discount(self):
        discount_percent = 0
        if self.discount_code and self.discount_code.is_valid():
            discount_percent = self.discount_code.discount

        if discount_percent != 0:
            return self.total_price - (self.total_price * (discount_percent / 100))
        return self.total_price


    def save(self, *args, **kwargs):
        self.total_price = self.calculate_total_price()
        self.final_price = self.calculate_final_price_with_discount()
        super().save(*args, **kwargs)


    def __str__(self):
        return f"Receipt for Order {self.order.id} - Total: {self.total_price}"
