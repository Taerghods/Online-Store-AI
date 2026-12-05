"""Transactional stock operations with an immutable inventory ledger."""
from collections import defaultdict

from rest_framework.exceptions import ValidationError
from django.db import transaction
from django.db.models import F

from products.models import Product
from orders.models import InventoryTransaction


def _record(product, stock_delta, transaction_type, order_id=None, reference=""):
    if stock_delta == 0:
        return
    InventoryTransaction.objects.create(
        product_id=product.pk,
        order_id=order_id,
        quantity_delta=stock_delta,
        balance_after=product.stock_remaining,
        transaction_type=transaction_type,
        reference=str(reference or "")[:100],
    )


def adjust_reserved_stock(product_id, delta_quantity, order_id=None, reference=""):
    """Positive delta reserves (decreases stock); negative delta releases."""
    if not delta_quantity:
        product = Product.objects.filter(pk=product_id).first()
        if product is None:
            raise ValidationError("محصول برای تغییر موجودی پیدا نشد.")
        return product

    with transaction.atomic():
        product = Product.objects.select_for_update().filter(pk=product_id).first()
        if product is None:
            raise ValidationError("محصول برای تغییر موجودی پیدا نشد.")

        if delta_quantity > 0:
            updated = Product.objects.filter(
                pk=product_id, stock_remaining__gte=delta_quantity
            ).update(stock_remaining=F("stock_remaining") - delta_quantity)
            if updated != 1:
                raise ValidationError(
                    f"موجودی محصول {product.name} برای این تعداد کافی نیست."
                )
            transaction_type = InventoryTransaction.TYPE_RESERVATION
            stock_delta = -delta_quantity
        else:
            Product.objects.filter(pk=product_id).update(
                stock_remaining=F("stock_remaining") + (-delta_quantity)
            )
            transaction_type = InventoryTransaction.TYPE_RESERVATION_RELEASE
            stock_delta = -delta_quantity

        product.refresh_from_db(fields=["stock_remaining"])
        _record(product, stock_delta, transaction_type, order_id, reference)
        return product


def release_stock(product_id, quantity, order_id=None, reference=""):
    if quantity <= 0:
        raise ValidationError("تعداد آزادسازی موجودی باید مثبت باشد.")
    return adjust_reserved_stock(product_id, -quantity, order_id, reference)


def reserve_stock(product_id, quantity, order_id=None, reference=""):
    if quantity <= 0:
        raise ValidationError("تعداد رزرو موجودی باید مثبت باشد.")
    return adjust_reserved_stock(product_id, quantity, order_id, reference)


def release_order_reservation(order, using=None, record_order=True):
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
    ledger_manager = InventoryTransaction.objects.using(using) if using else InventoryTransaction.objects
    product_ids = sorted(quantities)
    products = list(
        product_manager.select_for_update().filter(pk__in=product_ids).order_by("pk")
    )
    existing = {product.pk: product for product in products}

    for product_id in product_ids:
        product = existing.get(product_id)
        if product is None:
            continue
        product_manager.filter(pk=product_id).update(
            stock_remaining=F("stock_remaining") + quantities[product_id]
        )
        product.refresh_from_db(using=using, fields=["stock_remaining"])
        ledger_manager.create(
            product_id=product_id,
            order_id=order.pk if record_order else None,
            quantity_delta=quantities[product_id],
            balance_after=product.stock_remaining,
            transaction_type=InventoryTransaction.TYPE_RESERVATION_RELEASE,
            reference=f"order:{order.pk}:release",
        )

    from django.utils import timezone
    order.stock_released_at = timezone.now()
    return True


def restock_products(quantities_by_product, order_id=None, reference="return"):
    """Restock accepted return quantities and record each ledger movement."""
    normalized = {
        int(product_id): int(quantity)
        for product_id, quantity in quantities_by_product.items()
        if int(quantity) > 0
    }
    if not normalized:
        raise ValidationError("هیچ کالای معتبری برای بازگشت به موجودی وجود ندارد.")

    product_ids = sorted(normalized)
    products = list(
        Product.objects.select_for_update().filter(pk__in=product_ids).order_by("pk")
    )
    if len(products) != len(product_ids):
        raise ValidationError("یکی از محصولات برای بازگشت به موجودی پیدا نشد.")

    for product in products:
        quantity = normalized[product.pk]
        Product.objects.filter(pk=product.pk).update(
            stock_remaining=F("stock_remaining") + quantity
        )
        product.refresh_from_db(fields=["stock_remaining"])
        _record(
            product, quantity, InventoryTransaction.TYPE_RETURN,
            order_id=order_id, reference=reference,
        )
    return products
