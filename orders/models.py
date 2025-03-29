from django.db import models


class Cart(models.Model):
    user = models.ForeignKey('customers.CustomUser', null=True, on_delete=models.SET_NULL)
    session_key = models.CharField(max_length=40, null=True, blank=True)


class Order(models.Model):
    user = models.ForeignKey('customers.CustomUser', on_delete=models.CASCADE)
    status = models.CharField(max_length=20)
    total_price = models.DecimalField(max_digits=10, decimal_places=2)
    coupon = models.ForeignKey('products.Coupon', null=True, on_delete=models.SET_NULL)
    is_deleted = models.BooleanField(default=False)


class Order_item(models.Model):
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE)
    product = models.ForeignKey('products.Product', on_delete=models.CASCADE)
    order = models.ForeignKey(Order, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField()
    price_at_buy = models.IntegerField(default=0)


# حذف منطقی: توی همه مدل‌ها با is_deleted پیاده‌سازی شده و توی کوئری‌ها باید فیلتر بشه (مثلاً Model.objects.filter(is_deleted=False)).