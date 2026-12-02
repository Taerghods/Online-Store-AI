import requests
from django.conf import settings


class ZarinPalError(Exception):
    pass


def _base_url():
    if settings.ZARINPAL_SANDBOX:
        return "https://sandbox.zarinpal.com"

    return "https://payment.zarinpal.com"


def start_pay_url(authority):
    if settings.ZARINPAL_SANDBOX:
        host = "https://sandbox.zarinpal.com"
    else:
        host = "https://www.zarinpal.com"

    return f"{host}/pg/StartPay/{authority}"


def _post(endpoint, payload):
    try:
        response = requests.post(
            f"{_base_url()}/pg/v4/payment/{endpoint}.json",
            json=payload,
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            timeout=(5, 20),
        )
        response.raise_for_status()
        result = response.json()
    except (requests.RequestException, ValueError) as exc:
        raise ZarinPalError("ارتباط با درگاه پرداخت برقرار نشد.") from exc

    if not isinstance(result, dict):
        raise ZarinPalError("پاسخ نامعتبر از درگاه پرداخت.")

    return result


def request_payment(payment, callback_url):
    merchant_id = settings.ZARINPAL_MERCHANT_ID

    if not merchant_id:
        raise ZarinPalError("Merchant ID زرین‌پال تنظیم نشده است.")

    payload = {
        "merchant_id": merchant_id,
        "amount": payment.amount_rial,
        "callback_url": callback_url,
        "description": f"Payment for order #{payment.order_id}",
        "metadata": {
            "order_id": str(payment.order_id),
            "payment_id": str(payment.pk),
        },
    }

    result = _post("request", payload)
    data = result.get("data") or {}

    if data.get("code") != 100 or not data.get("authority"):
        errors = result.get("errors") or {}
        message = errors.get("message") or data.get("message")
        raise ZarinPalError(
            str(message or "درگاه درخواست پرداخت را نپذیرفت.")
        )

    return data


def verify_payment(payment):
    merchant_id = settings.ZARINPAL_MERCHANT_ID

    if not merchant_id:
        raise ZarinPalError("Merchant ID زرین‌پال تنظیم نشده است.")

    result = _post(
        "verify",
        {
            "merchant_id": merchant_id,
            "amount": payment.amount_rial,
            "authority": payment.authority,
        },
    )

    data = result.get("data") or {}
    return data
