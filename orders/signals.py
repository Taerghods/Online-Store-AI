from django.db.models.signals import pre_delete
from django.dispatch import receiver
from .models import OrderItem

@receiver(pre_delete, sender=OrderItem)
def restore_stock_on_delete(sender, instance, **kwargs):
    product = instance.product
    product.stock_remaining += instance.quantity
    product.save()