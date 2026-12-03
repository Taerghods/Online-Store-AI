from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase, override_settings

from orders.tasks import (
    send_order_email_notification_task,
    send_order_sms_notification_task,
)


class OrderNotificationTaskTests(SimpleTestCase):

    @patch("orders.tasks.send_mail", return_value=1)
    @patch("orders.tasks.render_to_string", return_value="<p>Order</p>")
    @patch("orders.tasks.Order.objects.select_related")
    def test_email_notification_is_sent(
        self, mock_orders, mock_render, mock_send_mail
    ):
        order = SimpleNamespace(
            pk=123,
            user=SimpleNamespace(email="customer@example.com"),
            status_buy="pending",
            receipt=SimpleNamespace(total_price=100000, final_price=90000),
            shipment=None,
            orderitem_set=SimpleNamespace(
                select_related=lambda *args: SimpleNamespace(
                    all=lambda: []
                )
            ),
        )
        mock_orders.return_value.get.return_value = order

        result = send_order_email_notification_task.run(123, "created")

        self.assertEqual(result["status"], "sent")
        mock_send_mail.assert_called_once()
        mock_render.assert_called_once()

    @override_settings(SMS_PROVIDER="", KAVENEGAR_API_KEY="")
    def test_sms_is_skipped_when_provider_is_not_configured(self):
        result = send_order_sms_notification_task.run(123, "created")

        self.assertEqual(result["status"], "skipped")
        self.assertEqual(result["reason"], "sms_not_configured")
