from celery import shared_task
from django.utils.timezone import now
from django.db import transaction
from products.models import Discount, Product
from orders.models import DiscountCode
import logging

logger = logging.getLogger(__name__)

@shared_task
def check_discount_expiration():
    current_time = now()

    expired_discount_ids = list(
        Discount.objects.filter(
            expires_at__lt=current_time,
            is_deleted=False,
            is_active=True,
        ).order_by("product_id", "pk").values_list("pk", flat=True)
    )

    discount_count = 0
    for discount_id in expired_discount_ids:
        product_id = Discount.objects.filter(pk=discount_id).values_list(
            "product_id", flat=True
        ).first()
        if product_id is None:
            continue

        with transaction.atomic():
            product = Product.objects.select_for_update().filter(
                pk=product_id
            ).first()
            if product is None:
                continue

            discount = (
                Discount.objects.select_for_update()
                .filter(
                    pk=discount_id,
                    product_id=product_id,
                    expires_at__lt=current_time,
                    is_deleted=False,
                    is_active=True,
                )
                .first()
            )
            if discount:
                discount.is_deleted = True
                discount.is_active = False
                discount.save(update_fields=[
                    "is_deleted", "is_active", "updated_at",
                ])
                discount_count += 1

    expired_codes = DiscountCode.objects.filter(expires_at__lte=current_time, is_deleted=False, is_active=True)
    code_count = expired_codes.update(is_active=False)

    logger.info(
        "Expired discounts: %s | Expired discount codes: %s",
        discount_count,
        code_count,
    )

    return {
        "expired_discounts": discount_count,
        "expired_codes": code_count,
    }

# python manage.py shell
# from products.tasks import check_discount_expiration
# check_discount_expiration.delay()