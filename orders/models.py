from django.utils.timezone import now
from django.core.validators import MinValueValidator, MaxValueValidator
from rest_framework.exceptions import ValidationError

from accounts.models import *
from products.models import *
from core.models import *


class DiscountCode(TimeMixin):
    code = models.CharField(max_length=6, unique=True)
    discount = models.DecimalField(max_digits=3, decimal_places=0, null=True, blank=True, default=0, validators=[MinValueValidator(0), MaxValueValidator(99)])
    expires_at = models.DateTimeField(blank=True, null=True)

    def save(self, *args, **kwargs):
        if not self.expires_at:
            self.expires_at = now() + timedelta(days=3)
        super().save(*args, **kwargs)


    def is_valid(self):
        return not self.is_deleted and now() <= self.expires_at


    def __str__(self):
        return f"Discount {self.discount}"


class Order(TimeMixin):
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE)
    status_buy = models.CharField(max_length=20, choices=[('pending', 'در انتظار'), ('shipped', 'ارسال شده'), ('delivered', 'تحویل شده')], default='pending')
    status_payment = models.CharField(max_length=20, choices=[('Paid', 'پرداخت شد'), ('Not_Paid', 'پرداخت نشد')], default='Not_Paid')

    def __str__(self):
        return f"Order {self.id} - {self.user.username}"


class Receipt(TimeMixin):
    order = models.OneToOneField(Order, on_delete=models.CASCADE)
    discount_code = models.OneToOneField(DiscountCode, null=True, blank=True, on_delete=models.SET_NULL)
    total_price = models.PositiveIntegerField(default=0)
    final_price = models.PositiveIntegerField(default=0)

    def calculate_total_price(self):
        return sum(i.price_with_discount for i in self.orderitem_set.all())

    def calculate_final_price_with_discount(self):
        if self.discount_code != 0:
            return self.total_price - (self.total_price * (self.discount_code.discount / 100))
        return self.total_price

    def save(self, *args, **kwargs):
        if not self.pk:  # اگر هنوز ذخیره نشده
            # if self.discount_code.discount:
            super().save(*args, **kwargs)
        self.total_price = self.calculate_total_price()
        self.final_price = self.calculate_final_price_with_discount()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Receipt {self.orderitems}"


class OrderItem(TimeMixin):
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    receipt = models.ForeignKey(Receipt, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField(default=1)
    price_with_discount = models.PositiveIntegerField(default=0)


    def save(self, *args, **kwargs):
        if self.quantity > self.product.stock_remaining:
            raise ValidationError(
                f"The stock of product {self.product.name} is insufficient. Available stock: {self.product.stock_remaining}"
            )

        self.product.stock_remaining -= self.quantity
        self.product.save()
        self.price_with_discount = self.calculate_price_with_discount()
        super().save(*args, **kwargs)


    def calculate_price_with_discount(self):
        try:
            discount_obj = Discount.objects.get(product=self.product)
            discount_percent = discount_obj.discount if discount_obj.is_valid() else 0
        except Discount.DoesNotExist:
            discount_percent = 0

        if discount_percent == 0:
            return self.product.price * self.quantity
        return (self.product.price - (self.product.price * (discount_percent / 100))) * self.quantity


    def __str__(self):
        return f"OrderItem {self.product.name}"


