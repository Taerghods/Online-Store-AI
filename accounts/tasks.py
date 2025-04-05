# from celery import shared_task
from django.utils import timezone
from datetime import timedelta
from .models import CustomUser

# @shared_task
def delete_inactive_users():
    threshold = timezone.now() - timedelta(days=3)
    inactive_users = CustomUser.objects.filter(
        date_joined__lt=threshold,
        is_active=False,
        is_deleted=False
    )
    inactive_users.update(is_deleted=True)