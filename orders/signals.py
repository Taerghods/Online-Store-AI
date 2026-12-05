"""Inventory-safe deletion hooks for order aggregates.

Django's cascade collector does not call OrderItem.delete(). A pre_delete
receiver on Order releases reserved stock before cascading order-item deletion.
"""
from django.db import transaction
from django.db.models.signals import pre_delete
from django.dispatch import receiver

from orders.models import Order


@receiver(pre_delete, sender=Order)
def release_order_inventory_before_cascade(sender, instance, using, **kwargs):
    if instance.stock_released_at is not None:
        return

    # Lock the aggregate before product rows, matching the Order -> Product
    # lock order used by cancellation and order-item inventory operations.
    with transaction.atomic(using=using):
        order = (
            Order.objects.using(using)
            .select_for_update()
            .filter(pk=instance.pk)
            .first()
        )
        if order is None or order.stock_released_at is not None:
            return

        from orders.services.inventory import release_order_reservation
        release_order_reservation(order, using=using, record_order=False)
