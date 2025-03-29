import os
from celery import Celery
from celery.schedules import crontab

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'Online-Store.settings')

app = Celery('Online-Store')
app.config_from_object('django.conf:settings', namespace='CELERY')
app.autodiscover_tasks()

# تنظیم زمان‌بندی با Celery Beat
app.conf.beat_schedule = {
    'delete-inactive-users-every-day': {
        'task': 'customers.tasks.delete_inactive_users',
        'schedule': crontab(minute='*/5'),  # هر روز ساعت ۰۰:۰۰
    },
}
app.conf.timezone = 'UTC'