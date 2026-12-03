from datetime import timedelta
from unittest.mock import patch

from django.test import TestCase
from django.utils.timezone import now

from accounts.models import CustomUser
from orders.models import DiscountCode
from orders.tasks import send_discount_code_notifications_task


class DiscountCodeNotificationTests(TestCase):
    def setUp(self):
        self.customer = CustomUser.objects.create_user(
            username="discount-notify-customer",
            email="discount-notify@example.com",
            password="Strong-test-password-123",
        )
        self.code = DiscountCode.objects.create(
            code="NOTIFY10",
            discount=10,
            expires_at=now() + timedelta(days=3),
        )
        self.code.assigned_users.add(self.customer)

    @patch("orders.tasks.send_mail", return_value=1)
    def test_sends_email_to_assigned_customer(self, mock_send_mail):
        result = send_discount_code_notifications_task.run(self.code.pk)

        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["email_sent"], 1)
        mock_send_mail.assert_called_once()
        self.assertIn("NOTIFY10", mock_send_mail.call_args.kwargs["message"])

    def test_inactive_coupon_is_not_sent(self):
        self.code.is_active = False
        self.code.save(update_fields=["is_active"])

        result = send_discount_code_notifications_task.run(self.code.pk)

        self.assertEqual(result["status"], "skipped")
        self.assertEqual(result["reason"], "discount_code_invalid")

    def test_coupon_without_assigned_customers_is_not_sent(self):
        self.code.assigned_users.clear()

        result = send_discount_code_notifications_task.run(self.code.pk)

        self.assertEqual(result["status"], "skipped")
        self.assertEqual(result["reason"], "no_assigned_customers")
