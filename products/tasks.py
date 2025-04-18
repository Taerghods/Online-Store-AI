from celery import shared_task
from django.utils.timezone import now
from products.models import Discount
from orders.models import DiscountCode


@shared_task
def check_discount_expiration():
    """Check and deactivate expired discounts"""
    expired_discounts = Discount.objects.filter(
        expires_at__lte=now(),
        is_deleted=False
    )
    expired_discounts.update(is_deleted=True)

    expired_codes = DiscountCode.objects.filter(
        expires_at__lte=now(),
        is_active=True
    )
    expired_codes.update(is_active=False)