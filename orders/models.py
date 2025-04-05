from django.utils.timezone import now
from django.core.validators import MinValueValidator, MaxValueValidator
from customers.models import *
from products.models import *
from core.models import *

#
# class Cart(TimeMixin):
#     user = models.ForeignKey(CustomUser, null=True, blank=True, on_delete=models.SET_NULL)
#     session_key = models.CharField(max_length=40, null=True, blank=True)
#
#     def __str__(self):
#         return f" cart {self.id} - {self.user.username if self.user else self.session_key}"
#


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


class OrderItem(TimeMixin):
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    receipt = models.ForeignKey('Receipt', on_delete=models.CASCADE, null=True, blank=True)
    quantity = models.PositiveIntegerField(default=1)
    price_with_discount = models.PositiveIntegerField(default=0)

    def save(self, *args, **kwargs):
        if self.quantity > self.product.stock:
            raise ValidationError(f"The stock of product {self.product.name} is insufficient. Available stock: {self.product.stock}")

        self.product.stock -= self.quantity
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


class Receipt(TimeMixin):
    discount_code = models.OneToOneField(DiscountCode, null=True, blank=True, on_delete=models.SET_NULL)
    total_price = models.PositiveIntegerField(default=0)
    final_price = models.PositiveIntegerField(default=0)

    def calculate_total_price(self):
        return sum(i.price_with_discount for i in self.orderitem_set.all())

    def calculate_final_price_with_discount(self):
        if self.discount_code and self.discount_code.discount != 0:
            return self.total_price - (self.total_price * (self.discount_code.discount / 100))
        return self.total_price

    def save(self, *args, **kwargs):
        if not self.pk:  # اگر هنوز ذخیره نشده
            super().save(*args, **kwargs)
        self.total_price = self.calculate_total_price()
        self.final_price = self.calculate_final_price_with_discount()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Receipt {self.id}"

# from django.db.models.signals import m2m_changed
# from django.dispatch import receiver
#
# # @receiver(m2m_changed, sender=Receipt.orderitems.through)
# # def update_receipt_prices(sender, instance, action, **kwargs):
# #     if action in ["post_add", "post_remove", "post_clear"]:
# #         instance.total_price = instance.calculate_total_price()
# #         instance.final_price = instance.calculate_final_price_with_discount()
# #         instance.save(update_fields=['total_price', 'final_price'])

class Order(TimeMixin):
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE)
    receipt = models.OneToOneField(Receipt, on_delete=models.CASCADE)
    status_buy = models.CharField(max_length=20, choices=[('pending', 'در انتظار'), ('shipped', 'ارسال شده'), ('delivered', 'تحویل شده')], default='pending')
    status_payment = models.CharField(max_length=20, choices=[('Paid', 'پرداخت شد'), ('Not_Paid', 'پرداخت نشد')], default='Not_Paid')

    def __str__(self):
        return f"Order {self.id} - {self.user.username}"
