from django.test import TestCase
from rest_framework.test import APIRequestFactory, force_authenticate
from rest_framework import status

from accounts.models import CustomUser
from orders.models import Order, OrderStatusHistory, Shipment
from orders.api.v1.views import OrderStatusUpdateView, OrderCancelView


class OrderLifecycleAPITests(TestCase):
    def setUp(self):
        self.factory = APIRequestFactory()

        self.customer = CustomUser.objects.create_user(
            username="lifecycle-customer",
            email="lifecycle-customer@example.com",
            password="Strong-test-password-123",
        )
        self.operator = CustomUser.objects.create_user(
            username="lifecycle-operator",
            email="lifecycle-operator@example.com",
            password="Strong-test-password-123",
        )
        self.operator.role = "operator"
        self.operator.save(update_fields=["role"])

        self.supervisor = CustomUser.objects.create_user(
            username="lifecycle-supervisor",
            email="lifecycle-supervisor@example.com",
            password="Strong-test-password-123",
        )
        self.supervisor.role = "supervisor"
        self.supervisor.save(update_fields=["role"])

        self.order = Order.objects.create(user=self.customer)

    def patch_status(self, user, new_status, order_id=None, note=""):
        request = self.factory.patch(
            "/orders/status/",
            {"status_buy": new_status, "note": note},
            format="json",
        )
        force_authenticate(request, user=user)
        return OrderStatusUpdateView.as_view()(
            request, order_id=order_id or self.order.pk
        )

    def test_operator_can_progress_order_through_all_paid_stages(self):
        self.order.status_payment = "Paid"
        self.order.save(update_fields=["status_payment"])

        for new_status in ("processing", "shipped", "delivered"):
            if new_status == "shipped":
                Shipment.objects.create(
                    order=self.order,
                    carrier="Test Carrier",
                    tracking_number="TEST-12345",
                )
            response = self.patch_status(
                self.operator, new_status, note="lifecycle test"
            )
            self.assertEqual(response.status_code, status.HTTP_200_OK)
            self.order.refresh_from_db()
            self.assertEqual(self.order.status_buy, new_status)

        self.assertEqual(
            OrderStatusHistory.objects.filter(order=self.order).count(), 3
        )

    def test_unpaid_order_cannot_enter_processing(self):
        response = self.patch_status(self.operator, "processing")
        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status_buy, "pending")
        self.assertFalse(
            OrderStatusHistory.objects.filter(order=self.order).exists()
        )

    def test_customer_cannot_change_order_status(self):
        response = self.patch_status(self.customer, "processing")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_supervisor_cannot_change_order_status(self):
        response = self.patch_status(self.supervisor, "processing")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_operator_cannot_skip_lifecycle_stage(self):
        self.order.status_payment = "Paid"
        self.order.save(update_fields=["status_payment"])

        response = self.patch_status(self.operator, "shipped")
        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status_buy, "pending")

    def test_invalid_status_is_rejected(self):
        response = self.patch_status(self.operator, "unknown")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_repeating_current_status_does_not_create_history(self):
        response = self.patch_status(self.operator, "pending")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            OrderStatusHistory.objects.filter(order=self.order).count(), 0
        )

    def test_status_change_records_actor_and_note(self):
        self.order.status_payment = "Paid"
        self.order.save(update_fields=["status_payment"])

        response = self.patch_status(
            self.operator, "processing", note="آماده‌سازی سفارش"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        history = OrderStatusHistory.objects.get(order=self.order)
        self.assertEqual(history.from_status, "pending")
        self.assertEqual(history.to_status, "processing")
        self.assertEqual(history.changed_by, self.operator)
        self.assertEqual(history.note, "آماده‌سازی سفارش")

    def test_cancellation_records_status_history(self):
        request = self.factory.post("/orders/cancel/")
        force_authenticate(request, user=self.customer)

        response = OrderCancelView.as_view()(
            request, order_id=self.order.pk
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.order.refresh_from_db()
        self.assertEqual(self.order.status_buy, "cancelled")

        history = OrderStatusHistory.objects.get(order=self.order)
        self.assertEqual(history.from_status, "pending")
        self.assertEqual(history.to_status, "cancelled")
        self.assertEqual(history.changed_by, self.customer)

    def test_repeated_cancellation_does_not_duplicate_history(self):
        request = self.factory.post("/orders/cancel/")
        force_authenticate(request, user=self.customer)

        first = OrderCancelView.as_view()(request, order_id=self.order.pk)
        self.assertEqual(first.status_code, status.HTTP_200_OK)

        request = self.factory.post("/orders/cancel/")
        force_authenticate(request, user=self.customer)
        second = OrderCancelView.as_view()(request, order_id=self.order.pk)

        self.assertEqual(second.status_code, status.HTTP_200_OK)
        self.assertEqual(
            OrderStatusHistory.objects.filter(
                order=self.order, to_status="cancelled"
            ).count(),
            1,
        )
