from celery import shared_task
from django.utils import timezone
from datetime import timedelta
from .models import Cart, Order, DiscountCode
from accounts.models import CustomUser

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

# ---------------- Order notifications ----------------

import json
import logging
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError

from django.conf import settings
from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.utils.html import strip_tags

logger = logging.getLogger(__name__)

ORDER_EVENTS = {
    "created": ("ثبت سفارش", "سفارش شما با موفقیت ثبت شد."),
    "processing": ("آماده‌سازی سفارش", "سفارش شما وارد مرحله آماده‌سازی شد."),
    "shipped": ("ارسال سفارش", "سفارش شما ارسال شد."),
    "delivered": ("تحویل سفارش", "سفارش شما تحویل داده شد."),
}

ORDER_STATUS_LABELS = {
    "pending": "در انتظار",
    "processing": "در حال پردازش",
    "shipped": "ارسال شده",
    "delivered": "تحویل شده",
    "cancelled": "لغو شده",
}


def _order_notification_context(order, event):
    event_title, event_message = ORDER_EVENTS[event]

    items = []
    for item in order.orderitem_set.select_related("product").all():
        items.append({
            "name": item.product.name,
            "quantity": item.quantity,
            "price": f"{item.discounted_price:,}",
        })

    receipt = getattr(order, "receipt", None)

    try:
        shipment = order.shipment
    except Exception:
        shipment = None

    return {
        "order": order,
        "event_title": event_title,
        "event_message": event_message,
        "status_label": ORDER_STATUS_LABELS.get(
            order.status_buy, order.status_buy
        ),
        "items": items,
        "total_price": f"{receipt.total_price:,}" if receipt else "نامشخص",
        "final_price": f"{receipt.final_price:,}" if receipt else "نامشخص",
        "shipment": shipment,
    }


def enqueue_order_notifications(order_id, event):
    """Queue email and SMS independently after the database commit."""
    try:
        send_order_email_notification_task.delay(order_id, event)
    except Exception:
        logger.exception(
            "Could not queue order email notification: order=%s event=%s",
            order_id, event,
        )

    try:
        send_order_sms_notification_task.delay(order_id, event)
    except Exception:
        logger.exception(
            "Could not queue order SMS notification: order=%s event=%s",
            order_id, event,
        )


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def send_order_email_notification_task(self, order_id, event):
    if event not in ORDER_EVENTS:
        return {"status": "skipped", "reason": "invalid_event"}

    try:
        order = Order.objects.select_related(
            "user", "receipt", "shipment"
        ).get(pk=order_id)
    except Order.DoesNotExist:
        return {"status": "skipped", "reason": "order_not_found"}

    email = (order.user.email or "").strip()
    if not email:
        return {"status": "skipped", "reason": "no_email"}

    try:
        context = _order_notification_context(order, event)
        html_message = render_to_string(
            "emails/order_notification.html", context
        )

        sent = send_mail(
            subject=f"{ORDER_EVENTS[event][0]} - سفارش #{order.pk}",
            message=strip_tags(html_message),
            from_email=(
                getattr(settings, "DEFAULT_FROM_EMAIL", "")
                or settings.EMAIL_HOST_USER
            ),
            recipient_list=[email],
            html_message=html_message,
            fail_silently=False,
        )

        if sent != 1:
            raise RuntimeError("Order notification email was not sent.")

        logger.info(
            "Order email notification sent: order=%s event=%s",
            order_id, event,
        )
        return {"status": "sent", "order_id": order_id, "event": event}

    except Exception as exc:
        logger.exception(
            "Order email notification failed: order=%s event=%s",
            order_id, event,
        )
        raise self.retry(exc=exc)


def _normalize_iranian_phone(phone):
    phone = "".join(ch for ch in str(phone or "") if ch.isdigit() or ch == "+")
    if phone.startswith("+98"):
        phone = "0" + phone[3:]
    elif phone.startswith("98") and len(phone) == 12:
        phone = "0" + phone[2:]
    return phone


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def send_order_sms_notification_task(self, order_id, event):
    if event not in ORDER_EVENTS:
        return {"status": "skipped", "reason": "invalid_event"}

    provider = getattr(settings, "SMS_PROVIDER", "").strip().lower()
    api_key = getattr(settings, "KAVENEGAR_API_KEY", "").strip()

    if provider != "kavenegar" or not api_key:
        return {"status": "skipped", "reason": "sms_not_configured"}

    try:
        order = Order.objects.select_related(
            "user", "shipment"
        ).get(pk=order_id)
    except Order.DoesNotExist:
        return {"status": "skipped", "reason": "order_not_found"}

    phone = _normalize_iranian_phone(order.user.tell)
    if not phone:
        return {"status": "skipped", "reason": "no_phone"}

    message = f"{ORDER_EVENTS[event][1]} شماره سفارش: {order.pk}"

    if event == "shipped":
        try:
            shipment = order.shipment
            message += (
                f" | {shipment.carrier}"
                f" | کد رهگیری: {shipment.tracking_number}"
            )
        except Exception:
            pass

    payload = {
        "receptor": phone,
        "message": message,
    }

    sender = getattr(settings, "KAVENEGAR_SENDER", "").strip()
    if sender:
        payload["sender"] = sender

    url = (
        f"https://api.kavenegar.com/v1/{api_key}/sms/send.json"
    )
    request = Request(
        url,
        data=urlencode(payload).encode("utf-8"),
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )

    try:
        with urlopen(request, timeout=15) as response:
            result = json.loads(response.read().decode("utf-8"))

        entries = result.get("return", {})
        if entries.get("status") != 200:
            raise RuntimeError(
                f"Kavenegar rejected SMS (status={entries.get('status')})."
            )

        logger.info(
            "Order SMS notification sent: order=%s event=%s",
            order_id, event,
        )
        return {"status": "sent", "order_id": order_id, "event": event}

    except (URLError, HTTPError, TimeoutError, ValueError, RuntimeError) as exc:
        logger.exception(
            "Order SMS notification failed: order=%s event=%s",
            order_id, event,
        )
        raise self.retry(exc=exc)


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def send_discount_code_notifications_task(self, discount_code_id):
    """Send an assigned discount code to its selected customers."""
    try:
        discount_code = DiscountCode.objects.prefetch_related(
            "assigned_users"
        ).get(pk=discount_code_id)
    except DiscountCode.DoesNotExist:
        return {"status": "skipped", "reason": "discount_code_not_found"}

    if not discount_code.is_valid():
        return {"status": "skipped", "reason": "discount_code_invalid"}

    users = discount_code.assigned_users.filter(
        is_active=True,
        role=CustomUser.Roles.CUSTOMER,
    )

    if not users.exists():
        return {"status": "skipped", "reason": "no_assigned_customers"}

    email_sent = 0
    sms_sent = 0
    errors = []

    for user in users:
        message = (
            f"کد تخفیف اختصاصی شما: {discount_code.code}\n"
            f"میزان تخفیف: {discount_code.discount}%\n"
            f"حداقل مبلغ سفارش: {discount_code.min_order_amount:,} تومان\n"
            f"مهلت استفاده: {discount_code.expires_at}"
        )

        if user.email:
            try:
                sent = send_mail(
                    subject="کد تخفیف اختصاصی فروشگاه",
                    message=message,
                    from_email=(
                        getattr(settings, "DEFAULT_FROM_EMAIL", "")
                        or settings.EMAIL_HOST_USER
                    ),
                    recipient_list=[user.email],
                    fail_silently=False,
                )
                if sent == 1:
                    email_sent += 1
            except Exception:
                logger.exception(
                    "Discount email failed: code=%s user=%s",
                    discount_code_id, user.pk,
                )
                errors.append(f"email:{user.pk}")

        phone = _normalize_iranian_phone(user.tell)
        provider = getattr(settings, "SMS_PROVIDER", "").strip().lower()
        api_key = getattr(settings, "KAVENEGAR_API_KEY", "").strip()

        if phone and provider == "kavenegar" and api_key:
            payload = {
                "receptor": phone,
                "message": message,
            }
            sender = getattr(settings, "KAVENEGAR_SENDER", "").strip()
            if sender:
                payload["sender"] = sender

            request = Request(
                f"https://api.kavenegar.com/v1/{api_key}/sms/send.json",
                data=urlencode(payload).encode("utf-8"),
                headers={"Content-Type": "application/x-www-form-urlencoded"},
                method="POST",
            )
            try:
                with urlopen(request, timeout=15) as response:
                    result = json.loads(response.read().decode("utf-8"))
                if result.get("return", {}).get("status") == 200:
                    sms_sent += 1
                else:
                    errors.append(f"sms:{user.pk}")
            except Exception:
                logger.exception(
                    "Discount SMS failed: code=%s user=%s",
                    discount_code_id, user.pk,
                )
                errors.append(f"sms:{user.pk}")

    return {
        "status": "completed",
        "email_sent": email_sent,
        "sms_sent": sms_sent,
        "errors": errors,
    }
