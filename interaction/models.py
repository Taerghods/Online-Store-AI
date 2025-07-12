from django.utils.translation import gettext_lazy as _    # , verbose_name=_("name")
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models
from accounts.models import CustomUser


class Comment(models.Model):
    product = models.ForeignKey('products.Product', on_delete=models.CASCADE, verbose_name=_("محصول"))
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, verbose_name=_("کاربر"))
    rating = models.IntegerField(default=1, validators=[MinValueValidator(1), MaxValueValidator(5)], verbose_name=_("رتبه"))
    text = models.TextField(verbose_name=_("نظر"))
    created_at = models.DateTimeField(auto_now_add=True, verbose_name=_("تاریخ ایجاد"))

    def __str__(self):
        return f"Comment by {self.user.username} on {self.product.name}"