from celery import shared_task
from django.utils import timezone
from datetime import timedelta
from .models import Cart

@shared_task
def clean_old_carts():
    """
    حذف سبدهای خرید قدیمی (بیش از 7 روز) برای کاربران غیرلاگین.
    """
    threshold = timezone.now() - timedelta(days=7)
    old_carts = Cart.objects.filter(user__isnull=True, created_at__lt=threshold)
    count = old_carts.count()
    old_carts.delete()
    return f"{count} old carts deleted."