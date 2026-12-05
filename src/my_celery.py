from __future__ import absolute_import, unicode_literals
import os
from celery import Celery
from celery.schedules import crontab, schedule

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'src.settings')

app = Celery('Online-Store')

app.config_from_object('django.conf:settings', namespace='CELERY')

app.autodiscover_tasks()

app.conf.beat_schedule = {
    'check-discount-expiration': {
        'task': 'products.tasks.check_discount_expiration',
        'schedule': crontab(hour=0, minute=0),  # Run daily at midnight
    },
    'clean-old-carts-every-day': {
        'task': 'orders.tasks.clean_old_carts',
        'schedule': crontab(hour=0, minute=0),
    },
    'dispatch-transactional-outbox': {
        'task': 'orders.tasks.dispatch_outbox_events_task',
        'schedule': schedule(10.0),
        'options': {'queue': 'default'},
    },
    'dispatch-outbox-deliveries': {
        'task': 'orders.tasks.dispatch_outbox_deliveries_task',
        'schedule': schedule(10.0),
        'options': {'queue': 'default'},
    },
}

