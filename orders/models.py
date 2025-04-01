from django.db import models
from django.utils.translation import gettext_lazy as _
from customers.models import CustomUser
from products.models import *
from core.models import TimeMixin



class Cart(TimeMixin):
    user = models.ForeignKey('customers.CustomUser', null=True, on_delete=models.SET_NULL)
    session_key = models.CharField(_('session key'), max_length=40, null=True, blank=True)

    def __str__(self):
        return f"Cart {self.id} - {self.user or self.session_key}"


class Order(TimeMixin):
    user = models.ForeignKey('customers.CustomUser', on_delete=models.CASCADE)
    # address = models.ForeignKey('customers.Address', on_delete=models.SET_NULL, null=True)
    status = models.CharField(_('status'), max_length=20,
                              choices=[('pending', 'Pending'), ('shipped', 'Shipped'), ('delivered', 'Delivered')])
    total_price = models.DecimalField(_('total_price'), max_digits=10, decimal_places=2)
    coupon = models.ForeignKey('products.Coupon', null=True, on_delete=models.SET_NULL)
    is_deleted = models.BooleanField(_('deleted'), default=False)

    def __str__(self):
        return f"Order {self.id} - {self.user.username}"


class Order_item(TimeMixin):
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE)
    product = models.ForeignKey('products.Product', on_delete=models.CASCADE)
    order = models.ForeignKey(Order, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField(_('quantity'), default=1)
    price_at_buy = models.IntegerField(_('price_at_buy'), default=0)


# حذف منطقی: توی همه مدل‌ها با is_deleted پیاده‌سازی شده و توی کوئری‌ها باید فیلتر بشه (مثلاً Model.objects.filter(is_deleted=False)).