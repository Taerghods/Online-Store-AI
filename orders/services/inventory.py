"""Transactional inventory operations shared by order workflows.

All product rows are locked in ascending primary-key order. Callers should
hold the owning Order lock before changing an order's reservation.
"""
from collections import defaultdict

from rest_framework.exceptions import ValidationError
from django.db import transaction
from django.db.models import F

from products.models import Product


def adjust_reserved_stock(product_id, delta_quantity):
    """Apply a reservation delta: positive reserves, negative releases."""
    with transaction.atomic():
        product = Product.objects.select_for_update().filter(pk=product_id).first()
        if product is None:
            raise ValidationError("محصول برای تغییر موجودی پیدا نشد.")

        if delta_quantity > 0:
            updated = Product.objects.filter(
                pk=product_id,
                stock_remaining__gte=delta_quantity,
            ).update(stock_remaining=F("stock_remaining") - delta_quantity)
            if updated != 1:
                raise ValidationError(
                    f"موجودی محصول {product.name} برای این تعداد کافی نیست."
                )
        elif delta_quantity < 0:
            Product.objects.filter(pk=product_id).update(
                stock_remaining=F("stock_remaining") + (-delta_quantity)
            )

        product.refresh_from_db(fields=["stock_remaining"])
        return product


def release_stock(product_id, quantity):
    if quantity <= 0:
        raise ValidationError("تعداد آزادسازی موجودی باید مثبت باشد.")
    return adjust_reserved_stock(product_id, -quantity)


def reserve_stock(product_id, quantity):
    if quantity <= 0:
        raise ValidationError("تعداد رزرو موجودی باید مثبت باشد.")
    return adjust_reserved_stock(product_id, quantity)


def release_order_reservation(order, using=None):
    """Release all order reservations once; caller must lock the Order row."""
    if order.stock_released_at is not None:
        return False

    quantities = defaultdict(int)
    order_items = order.orderitem_set
    if using:
        order_items = order_items.using(using)
    for row in order_items.values("product_id", "quantity"):
        quantities[row["product_id"]] += row["quantity"]

    product_manager = Product.objects.using(using) if using else Product.objects
    product_ids = sorted(quantities)
    products = list(
        product_manager.select_for_update()
        .filter(pk__in=product_ids)
        .order_by("pk")
    )
    existing_ids = {product.pk for product in products}

    for product_id in product_ids:
        if product_id in existing_ids:
            product_manager.filter(pk=product_id).update(
                stock_remaining=F("stock_remaining") + quantities[product_id]
            )

    from django.utils import timezone
    order.stock_released_at = timezone.now()
    return True


def restock_products(quantities_by_product):
    """Restock accepted return quantities with deterministic row locking."""
    normalized = {
        int(product_id): int(quantity)
        for product_id, quantity in quantities_by_product.items()
        if int(quantity) > 0
    }
    if not normalized:
        raise ValidationError("هیچ کالای معتبری برای بازگشت به موجودی وجود ندارد.")

    product_ids = sorted(normalized)
    products = list(
        Product.objects.select_for_update()
        .filter(pk__in=product_ids)
        .order_by("pk")
    )
    if len(products) != len(product_ids):
        raise ValidationError("یکی از محصولات برای بازگشت به موجودی پیدا نشد.")

    for product in products:
        Product.objects.filter(pk=product.pk).update(
            stock_remaining=F("stock_remaining") + normalized[product.pk]
        )
    return products
