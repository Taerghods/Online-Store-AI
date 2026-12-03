import django.db.models.deletion
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('orders', '0005_order_stock_released_at_alter_order_status_buy'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AlterField(
            model_name='order',
            name='status_buy',
            field=models.CharField(
                choices=[
                    ('pending', 'در انتظار'),
                    ('processing', 'در حال پردازش'),
                    ('shipped', 'ارسال شده'),
                    ('delivered', 'تحویل شده'),
                    ('cancelled', 'لغو شده'),
                ],
                default='pending',
                max_length=20,
                verbose_name='وضعیت خرید',
            ),
        ),
        migrations.CreateModel(
            name='OrderStatusHistory',
            fields=[
                ('id', models.BigAutoField(
                    auto_created=True,
                    primary_key=True,
                    serialize=False,
                    verbose_name='ID',
                )),
                ('from_status', models.CharField(
                    max_length=20,
                    verbose_name='وضعیت قبلی',
                )),
                ('to_status', models.CharField(
                    max_length=20,
                    verbose_name='وضعیت جدید',
                )),
                ('changed_at', models.DateTimeField(
                    default=django.utils.timezone.now,
                    db_index=True,
                )),
                ('note', models.CharField(
                    blank=True,
                    max_length=500,
                    verbose_name='توضیحات',
                )),
                ('changed_by', models.ForeignKey(
                    blank=True,
                    null=True,
                    on_delete=django.db.models.deletion.SET_NULL,
                    related_name='order_status_changes',
                    to=settings.AUTH_USER_MODEL,
                    verbose_name='تغییردهنده',
                )),
                ('order', models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name='status_history',
                    to='orders.order',
                    verbose_name='سفارش',
                )),
            ],
            options={
                'verbose_name': 'تاریخچه وضعیت سفارش',
                'verbose_name_plural': 'تاریخچه وضعیت سفارش‌ها',
                'ordering': ('-changed_at', '-id'),
            },
        ),
    ]
