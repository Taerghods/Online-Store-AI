from celery import shared_task
from django.utils.timezone import now
from products.models import Discount
from orders.models import DiscountCode
import logging

logger = logging.getLogger(__name__)

@shared_task
def check_discount_expiration():
    current_time = now()

    expired_discounts = Discount.objects.filter(expires_at__lt=current_time, is_deleted=False, is_active=True)
    discount_count = expired_discounts.update(is_deleted=True, is_active=False)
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