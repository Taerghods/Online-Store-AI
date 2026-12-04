from datetime import datetime, time, timedelta

from django.db.models import Count, Q, Sum
from django.utils import timezone

from orders.models import Order, OrderItem, Payment, Refund


def get_sales_dashboard_data(start_date, end_date):
    start_datetime = timezone.make_aware(
        datetime.combine(start_date, time.min)
    )
    end_datetime = timezone.make_aware(
        datetime.combine(end_date + timedelta(days=1), time.min)
    )

    paid_payments = Payment.objects.filter(
        status=Payment.STATUS_PAID,
        is_deleted=False,
        order__is_deleted=False,
    ).filter(
        Q(paid_at__gte=start_datetime, paid_at__lt=end_datetime)
        | Q(
            paid_at__isnull=True,
            updated_at__gte=start_datetime,
            updated_at__lt=end_datetime,
        )
    ).exclude(order__status_buy="cancelled")

    gross_sales = paid_payments.aggregate(
        total=Sum("amount_toman")
    )["total"] or 0

    paid_order_count = paid_payments.values("order_id").distinct().count()

    successful_refunds = Refund.objects.filter(
        status=Refund.STATUS_PAID,
        is_deleted=False,
        payment__status=Payment.STATUS_PAID,
        payment__order__is_deleted=False,
    ).exclude(
        payment__order__status_buy="cancelled"
    ).filter(
        Q(
            processed_at__gte=start_datetime,
            processed_at__lt=end_datetime,
        )
        | Q(
            processed_at__isnull=True,
            updated_at__gte=start_datetime,
            updated_at__lt=end_datetime,
        )
    )

    refund_total = successful_refunds.aggregate(
        total=Sum("amount_toman")
    )["total"] or 0

    orders_by_status = Order.objects.filter(
        created_at__gte=start_datetime,
        created_at__lt=end_datetime,
        is_deleted=False,
    ).values("status_buy").annotate(
        total=Count("id")
    ).order_by("status_buy")

    status_labels = {
        "pending": "در انتظار",
        "processing": "در حال پردازش",
        "shipped": "ارسال شده",
        "delivered": "تحویل شده",
        "cancelled": "لغو شده",
    }

    status_rows = [
        {
            "label": status_labels.get(row["status_buy"], row["status_buy"]),
            "count": row["total"],
        }
        for row in orders_by_status
    ]

    paid_order_ids = paid_payments.values("order_id").distinct()

    top_products = OrderItem.objects.filter(
        order_id__in=paid_order_ids,
        order__is_deleted=False,
        is_deleted=False,
        product__is_deleted=False,
    ).values(
        "product__name"
    ).annotate(
        units_sold=Sum("quantity"),
        revenue=Sum("discounted_price"),
    ).order_by(
        "-units_sold", "-revenue"
    )[:10]

    daily_totals = {}

    for paid_at, updated_at, amount in paid_payments.values_list(
        "paid_at", "updated_at", "amount_toman"
    ):
        effective_paid_at = paid_at or updated_at
        local_date = timezone.localtime(effective_paid_at).date()
        daily_totals[local_date] = daily_totals.get(local_date, 0) + amount

    sales_chart = []
    current_date = start_date

    while current_date <= end_date:
        sales_chart.append({
            "date": current_date,
            "label": current_date.strftime("%m/%d"),
            "amount": daily_totals.get(current_date, 0),
        })
        current_date += timedelta(days=1)

    max_daily_sales = max(
        (item["amount"] for item in sales_chart),
        default=0,
    )

    for item in sales_chart:
        item["height"] = (
            round(item["amount"] * 100 / max_daily_sales)
            if max_daily_sales else 0
        )

    return {
        "gross_sales": gross_sales,
        "refund_total": refund_total,
        "net_sales": gross_sales - refund_total,
        "paid_order_count": paid_order_count,
        "average_order": (
            round(gross_sales / paid_order_count)
            if paid_order_count else 0
        ),
        "status_rows": status_rows,
        "top_products": top_products,
        "sales_chart": sales_chart,
    }
