"""Preserve order history by preventing deletion of referenced products."""
from django.db.models.deletion import ProtectedError
from django.db.models.signals import pre_delete
from django.dispatch import receiver

from products.models import Product


@receiver(pre_delete, sender=Product)
def protect_products_with_order_history(sender, instance, using, **kwargs):
    from orders.models import OrderItem

    if OrderItem.objects.using(using).filter(product_id=instance.pk).exists():
        raise ProtectedError(
            "محصول دارای سابقه سفارش است و قابل حذف نیست.",
            OrderItem.objects.using(using).filter(product_id=instance.pk),
        )
