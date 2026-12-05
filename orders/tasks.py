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


def enqueue_order_notifications(order_id, event, *, raise_on_error=False):
    """Queue email and SMS; outbox consumers may request broker errors to bubble up."""
    errors = []
    try:
        send_order_email_notification_task.delay(order_id, event)
    except Exception as exc:
        logger.exception(
            "Could not queue order email notification: order=%s event=%s",
            order_id, event,
        )
        errors.append(exc)

    try:
        send_order_sms_notification_task.delay(order_id, event)
    except Exception as exc:
        logger.exception(
            "Could not queue order SMS notification: order=%s event=%s",
            order_id, event,
        )
        errors.append(exc)

    if errors and raise_on_error:
        raise RuntimeError(
            f"Could not queue {len(errors)} order notification task(s)."
        ) from errors[0]
    return {"queued": 2 - len(errors), "errors": len(errors)}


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

# ---------------- Transactional outbox ----------------

from django.db import transaction as db_transaction
from django.db.models import Q
from orders.models import OutboxEvent, OutboxDelivery


@shared_task(
    bind=True, max_retries=3, default_retry_delay=30,
    acks_late=True, reject_on_worker_lost=True,
)
def process_outbox_event_task(self, event_id):
    """Fan out an event into durable, unique per-channel delivery rows."""
    try:
        event = OutboxEvent.objects.get(event_id=event_id)
    except OutboxEvent.DoesNotExist:
        return {"status": "skipped", "reason": "event_not_found"}

    if event.event_type == "order.created":
        channels = (OutboxDelivery.CHANNEL_EMAIL, OutboxDelivery.CHANNEL_SMS)
    elif event.event_type == "order.status_changed":
        target_status = event.payload.get("to_status")
        channels = (
            (OutboxDelivery.CHANNEL_EMAIL, OutboxDelivery.CHANNEL_SMS)
            if target_status in ORDER_EVENTS else ()
        )
    else:
        logger.info(
            "Outbox event retained without notification fanout: id=%s type=%s",
            event.event_id, event.event_type,
        )
        return {"status": "processed", "event_id": str(event.event_id), "deliveries": 0}

    try:
        with db_transaction.atomic():
            for channel in channels:
                OutboxDelivery.objects.get_or_create(event=event, channel=channel)
    except Exception as exc:
        logger.exception("Outbox fanout failed: event=%s", event.event_id)
        raise self.retry(exc=exc)

    return {
        "status": "processed",
        "event_id": str(event.event_id),
        "deliveries": len(channels),
    }



@shared_task
def dispatch_outbox_deliveries_task(batch_size=100, stale_after_seconds=300):
    """Queue due channel deliveries and recover stale queued/processing rows."""
    now = timezone.now()
    stale_before = now - timedelta(seconds=stale_after_seconds)
    with db_transaction.atomic():
        deliveries = list(
            OutboxDelivery.objects.select_for_update(skip_locked=True)
            .filter(
                Q(status=OutboxDelivery.STATUS_PENDING, available_at__lte=now)
                | Q(status=OutboxDelivery.STATUS_QUEUED, locked_at__lt=stale_before)
                | Q(status=OutboxDelivery.STATUS_PROCESSING, locked_at__lt=stale_before)
            )
            .order_by("created_at", "pk")[:batch_size]
        )
        for delivery in deliveries:
            delivery.status = OutboxDelivery.STATUS_QUEUED
            delivery.locked_at = now
            delivery.save(update_fields=["status", "locked_at"])

    queued = failed = 0
    for delivery in deliveries:
        try:
            send_outbox_delivery_task.delay(delivery.pk)
        except Exception as exc:
            failed += 1
            delay = min(3600, 5 * (2 ** min(delivery.attempts, 10)))
            OutboxDelivery.objects.filter(pk=delivery.pk).update(
                status=OutboxDelivery.STATUS_PENDING,
                locked_at=None,
                available_at=timezone.now() + timedelta(seconds=delay),
                last_error=str(exc)[:4000],
            )
        else:
            queued += 1
    return {"claimed": len(deliveries), "queued": queued, "failed": failed}


def _claim_outbox_delivery(delivery_id):
    now = timezone.now()
    stale_before = now - timedelta(minutes=5)
    with db_transaction.atomic():
        delivery = OutboxDelivery.objects.select_for_update().get(pk=delivery_id)
        if delivery.status in (
            OutboxDelivery.STATUS_SENT,
            OutboxDelivery.STATUS_SKIPPED,
            OutboxDelivery.STATUS_FAILED,
        ):
            return None
        if (
            delivery.status == OutboxDelivery.STATUS_PROCESSING
            and delivery.locked_at
            and delivery.locked_at >= stale_before
        ):
            return None
        if (
            delivery.status == OutboxDelivery.STATUS_QUEUED
            and delivery.locked_at
            and delivery.locked_at >= stale_before
        ):
            # A queued task is allowed to claim the row; duplicate tasks are
            # serialized by select_for_update and the processing state below.
            pass
        delivery.status = OutboxDelivery.STATUS_PROCESSING
        delivery.locked_at = now
        delivery.attempts += 1
        delivery.save(update_fields=["status", "locked_at", "attempts"])
        return delivery


def _finish_outbox_delivery(delivery_id, status, *, error=""):
    updates = {
        "status": status,
        "locked_at": None,
        "last_error": error[:4000],
    }
    if status == OutboxDelivery.STATUS_SENT:
        updates["sent_at"] = timezone.now()
    OutboxDelivery.objects.filter(pk=delivery_id).update(**updates)


@shared_task(acks_late=True, reject_on_worker_lost=True)
def send_outbox_delivery_task(delivery_id):
    """Send one channel; database state makes duplicate queue messages harmless."""
    try:
        delivery = _claim_outbox_delivery(delivery_id)
    except OutboxDelivery.DoesNotExist:
        return {"status": "skipped", "reason": "delivery_not_found"}
    if delivery is None:
        return {"status": "skipped", "reason": "already_handled_or_leased"}

    try:
        event = delivery.event
        order = Order.objects.select_related("user", "receipt", "shipment").get(
            pk=event.aggregate_id
        )
        event_name = "created" if event.event_type == "order.created" else event.payload.get("to_status")
        if event_name not in ORDER_EVENTS:
            _finish_outbox_delivery(delivery.pk, OutboxDelivery.STATUS_SKIPPED)
            return {"status": "skipped", "reason": "unsupported_event"}

        if delivery.channel == OutboxDelivery.CHANNEL_EMAIL:
            email = (order.user.email or "").strip()
            if not email:
                _finish_outbox_delivery(delivery.pk, OutboxDelivery.STATUS_SKIPPED)
                return {"status": "skipped", "reason": "no_email"}
            context = _order_notification_context(order, event_name)
            html_message = render_to_string("emails/order_notification.html", context)
            sent = send_mail(
                subject=f"{ORDER_EVENTS[event_name][0]} - سفارش #{order.pk}",
                message=strip_tags(html_message),
                from_email=(getattr(settings, "DEFAULT_FROM_EMAIL", "") or settings.EMAIL_HOST_USER),
                recipient_list=[email],
                html_message=html_message,
                fail_silently=False,
            )
            if sent != 1:
                raise RuntimeError("Order notification email was not sent.")
        elif delivery.channel == OutboxDelivery.CHANNEL_SMS:
            provider = getattr(settings, "SMS_PROVIDER", "").strip().lower()
            api_key = getattr(settings, "KAVENEGAR_API_KEY", "").strip()
            if provider != "kavenegar" or not api_key:
                _finish_outbox_delivery(delivery.pk, OutboxDelivery.STATUS_SKIPPED)
                return {"status": "skipped", "reason": "sms_not_configured"}
            phone = _normalize_iranian_phone(order.user.tell)
            if not phone:
                _finish_outbox_delivery(delivery.pk, OutboxDelivery.STATUS_SKIPPED)
                return {"status": "skipped", "reason": "no_phone"}
            message = f"{ORDER_EVENTS[event_name][1]} شماره سفارش: {order.pk}"
            if event_name == "shipped":
                try:
                    shipment = order.shipment
                    message += f" | {shipment.carrier} | کد رهگیری: {shipment.tracking_number}"
                except Exception:
                    pass
            payload = {"receptor": phone, "message": message}
            sender = getattr(settings, "KAVENEGAR_SENDER", "").strip()
            if sender:
                payload["sender"] = sender
            request = Request(
                f"https://api.kavenegar.com/v1/{api_key}/sms/send.json",
                data=urlencode(payload).encode("utf-8"),
                headers={"Content-Type": "application/x-www-form-urlencoded"},
                method="POST",
            )
            with urlopen(request, timeout=15) as response:
                result = json.loads(response.read().decode("utf-8"))
            if result.get("return", {}).get("status") != 200:
                raise RuntimeError("Kavenegar rejected the SMS request.")
        else:
            _finish_outbox_delivery(delivery.pk, OutboxDelivery.STATUS_SKIPPED)
            return {"status": "skipped", "reason": "unknown_channel"}

        _finish_outbox_delivery(delivery.pk, OutboxDelivery.STATUS_SENT)
        logger.info("Outbox delivery sent: event=%s channel=%s", event.event_id, delivery.channel)
        return {"status": "sent", "delivery_id": delivery.pk}
    except Exception as exc:
        logger.exception("Outbox delivery failed: delivery=%s", delivery_id)
        latest = OutboxDelivery.objects.get(pk=delivery_id)
        terminal = latest.attempts >= 4
        delay = min(3600, 5 * (2 ** min(latest.attempts, 10)))
        OutboxDelivery.objects.filter(pk=delivery_id).update(
            status=(OutboxDelivery.STATUS_FAILED if terminal else OutboxDelivery.STATUS_PENDING),
            locked_at=None,
            available_at=timezone.now() + timedelta(seconds=delay),
            last_error=str(exc)[:4000],
        )
        if terminal:
            return {"status": "failed", "delivery_id": delivery_id}
        raise



@shared_task
def dispatch_outbox_events_task(batch_size=100, stale_after_seconds=300):
    """Publish pending outbox events to Celery; delivery fanout is tracked separately."""
    now = timezone.now()
    stale_before = now - timedelta(seconds=stale_after_seconds)
    with db_transaction.atomic():
        events = list(
            OutboxEvent.objects.select_for_update(skip_locked=True)
            .filter(
                Q(status=OutboxEvent.STATUS_PENDING, available_at__lte=now)
                | Q(status=OutboxEvent.STATUS_PROCESSING, locked_at__lt=stale_before)
            )
            .order_by("created_at", "pk")[:batch_size]
        )
        for event in events:
            event.status = OutboxEvent.STATUS_PROCESSING
            event.locked_at = now
            event.attempts += 1
            event.save(update_fields=["status", "locked_at", "attempts"])

    published = failed = 0
    for event in events:
        try:
            process_outbox_event_task.delay(str(event.event_id))
        except Exception as exc:
            failed += 1
            retry_delay = min(3600, 2 ** min(event.attempts, 10) * 5)
            event.last_error = str(exc)[:4000]
            event.locked_at = None
            if event.attempts >= 12:
                event.status = OutboxEvent.STATUS_FAILED
            else:
                event.status = OutboxEvent.STATUS_PENDING
                event.available_at = timezone.now() + timedelta(seconds=retry_delay)
            event.save(update_fields=["last_error", "locked_at", "status", "available_at"])
        else:
            event.status = OutboxEvent.STATUS_PUBLISHED
            event.published_at = timezone.now()
            event.locked_at = None
            event.last_error = ""
            event.save(update_fields=["status", "published_at", "locked_at", "last_error"])
            published += 1
    return {"claimed": len(events), "published": published, "failed": failed}
