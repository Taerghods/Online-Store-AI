from django.test import TransactionTestCase
import json

from django.test import TestCase
from rest_framework.test import APIClient

from accounts.models import CustomUser
from orders.models import Cart
from products.models import Product, Category


class CartQuantityUpdateTests(TestCase):
    def setUp(self):
        self.client = APIClient()

        self.category = Category.objects.create(name="Test Category")

        self.product = Product.objects.create(
            name="Test Product",
            brand="Test Brand",
            stock=10,
            stock_remaining=10,
            price=1000,
            category=self.category,
        )

        self.user = CustomUser.objects.create_user(
            username="cart_user",
            email="cart@example.com",
            password="test12345",
        )

        self.url = "/orders_api/cart/"

    def test_guest_can_decrease_quantity(self):
        self.client.cookies["cart"] = json.dumps([
            {"product_id": self.product.id, "quantity": 3}
        ])

        response = self.client.post(
            self.url,
            {"product_id": self.product.id, "quantity": -1},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["item"]["quantity"], 2)

    def test_guest_decrease_to_zero_removes_item(self):
        self.client.cookies["cart"] = json.dumps([
            {"product_id": self.product.id, "quantity": 2}
        ])

        response = self.client.post(
            self.url,
            {"product_id": self.product.id, "quantity": -2},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["item"]["quantity"], 0)
        self.assertEqual(json.loads(response.cookies["cart"].value), [])

    def test_guest_cannot_exceed_stock(self):
        self.client.cookies["cart"] = json.dumps([
            {"product_id": self.product.id, "quantity": 4}
        ])

        response = self.client.post(
            self.url,
            {"product_id": self.product.id, "quantity": 7},
            format="json",
        )

        self.assertEqual(response.status_code, 400)

    def test_authenticated_user_can_decrease_quantity(self):
        self.client.force_authenticate(user=self.user)

        Cart.objects.create(
            user=self.user,
            product=self.product,
            quantity=3,
        )

        response = self.client.post(
            self.url,
            {"product_id": self.product.id, "quantity": -1},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["item"]["quantity"], 2)

    def test_authenticated_user_decrease_to_zero_removes_item(self):
        self.client.force_authenticate(user=self.user)

        Cart.objects.create(
            user=self.user,
            product=self.product,
            quantity=2,
        )

        response = self.client.post(
            self.url,
            {"product_id": self.product.id, "quantity": -2},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["item"]["quantity"], 0)
        self.assertFalse(
            Cart.objects.filter(user=self.user, product=self.product).exists()
        )

    def test_authenticated_user_cannot_exceed_stock(self):
        self.client.force_authenticate(user=self.user)

        Cart.objects.create(
            user=self.user,
            product=self.product,
            quantity=4,
        )

        response = self.client.post(
            self.url,
            {"product_id": self.product.id, "quantity": 7},
            format="json",
        )

        self.assertEqual(response.status_code, 400)

class CheckoutIdempotencyTests(TestCase):
    def setUp(self):
        from orders.models import Order, OrderItem, Receipt

        self.Order = Order
        self.OrderItem = OrderItem
        self.Receipt = Receipt

        self.client = APIClient()
        self.user = CustomUser.objects.create_user(
            username="checkout_user",
            email="checkout@example.com",
            password="test12345",
        )
        self.client.force_authenticate(user=self.user)

        self.category = Category.objects.create(name="Checkout Category")
        self.product = Product.objects.create(
            name="Checkout Product",
            brand="Test Brand",
            stock=10,
            stock_remaining=10,
            price=1000,
            category=self.category,
        )

        self.url = "/orders_api/checkout/"
        self.key = "checkout-test-key-001"
        self.payload = {
            "cart_items": [
                {"product_id": self.product.id, "quantity": 2}
            ],
            "new_address": {
                "province": "Test Province",
                "city": "Test City",
                "street": "Test Street",
                "zip_code": "1234567890",
            },
            "discount_code": None,
        }

    def checkout(self, payload=None, key=None):
        return self.client.post(
            self.url,
            self.payload if payload is None else payload,
            format="json",
            HTTP_IDEMPOTENCY_KEY=key or self.key,
        )

    def test_checkout_creates_order_and_reserves_stock(self):
        response = self.checkout()

        self.assertEqual(response.status_code, 201)
        self.assertEqual(self.Order.objects.filter(user=self.user).count(), 1)
        self.assertEqual(self.OrderItem.objects.count(), 1)
        self.assertEqual(self.Receipt.objects.count(), 1)

        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_remaining, 8)

    def test_retry_with_same_key_returns_existing_order(self):
        first_response = self.checkout()
        second_response = self.checkout()

        self.assertEqual(first_response.status_code, 201)
        self.assertEqual(second_response.status_code, 200)
        self.assertEqual(
            first_response.data["order"]["id"],
            second_response.data["order"]["id"],
        )
        self.assertEqual(self.Order.objects.filter(user=self.user).count(), 1)
        self.assertEqual(self.OrderItem.objects.count(), 1)

        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_remaining, 8)

    def test_same_key_with_different_payload_returns_conflict(self):
        first_response = self.checkout()

        changed_payload = {
            **self.payload,
            "cart_items": [
                {"product_id": self.product.id, "quantity": 3}
            ],
        }
        second_response = self.checkout(payload=changed_payload)

        self.assertEqual(first_response.status_code, 201)
        self.assertEqual(second_response.status_code, 409)
        self.assertEqual(self.Order.objects.filter(user=self.user).count(), 1)

        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_remaining, 8)

    def test_insufficient_stock_does_not_create_order(self):
        insufficient_payload = {
            **self.payload,
            "cart_items": [
                {"product_id": self.product.id, "quantity": 11}
            ],
        }
        response = self.checkout(payload=insufficient_payload)

        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.Order.objects.filter(user=self.user).count(), 0)
        self.assertEqual(self.OrderItem.objects.count(), 0)
        self.assertEqual(self.Receipt.objects.count(), 0)

        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_remaining, 10)


class OrderHistoryAPITests(TestCase):
    def setUp(self):
        from orders.models import Order, OrderItem, Receipt

        self.Order = Order
        self.OrderItem = OrderItem
        self.Receipt = Receipt
        self.client = APIClient()
        self.user = CustomUser.objects.create_user(
            username='history_user', email='history@example.com', password='test12345'
        )
        self.other_user = CustomUser.objects.create_user(
            username='other_history_user', email='other-history@example.com', password='test12345'
        )
        self.category = Category.objects.create(name='History Category')
        self.product = Product.objects.create(
            name='History Product', brand='Test Brand', stock=10,
            stock_remaining=10, price=2500, category=self.category,
        )
        self.url = '/orders_api/history/'

    def create_order(self, user, quantity, key):
        order = self.Order.objects.create(
            user=user,
            idempotency_key=key,
            snapping_province='تهران',
            snapping_city='تهران',
            snapping_street='خیابان نمونه',
            snapping_zip_code='1234567890',
        )
        self.OrderItem.objects.create(
            order=order, product=self.product, quantity=quantity
        )
        self.Receipt.objects.create(order=order)
        return order

    def test_history_requires_authentication(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 401)

    def test_user_sees_only_own_orders_with_items_and_receipt(self):
        own_order = self.create_order(self.user, 2, 'history-own-001')
        self.create_order(self.other_user, 1, 'history-other-001')
        self.client.force_authenticate(user=self.user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data['orders']), 1)
        order_data = response.data['orders'][0]
        self.assertEqual(order_data['id'], own_order.id)
        self.assertEqual(order_data['status_payment'], 'Not_Paid')
        self.assertEqual(order_data['items'][0]['product_name'], 'History Product')
        self.assertEqual(order_data['items'][0]['quantity'], 2)
        self.assertEqual(order_data['receipt']['final_price'], 5000)

    def test_history_returns_empty_list_for_user_without_orders(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, {'orders': []})


# ---------------------------------------------------------------------
# ZarinPal Payment Tests
# ---------------------------------------------------------------------

from unittest.mock import patch

from django.test import override_settings

from orders.models import Order, Receipt, Payment
from orders.services.zarinpal import ZarinPalError


@override_settings(
    ZARINPAL_SANDBOX=True,
    ZARINPAL_CALLBACK_URL="https://example.com/orders_api/payment/zarinpal/callback/",
)
class ZarinPalPaymentTests(TestCase):

    def setUp(self):
        self.client = APIClient()

        self.user = CustomUser.objects.create_user(
            username="zarinpal_user",
            email="zarinpal@example.com",
            password="test12345",
        )
        self.client.force_authenticate(user=self.user)

        self.order = Order.objects.create(user=self.user)

        self.receipt = Receipt.objects.create(order=self.order)

        # Receipt.save() recalculates its price, so set the test amount
        # directly after creation.
        Receipt.objects.filter(pk=self.receipt.pk).update(
            final_price=12500
        )

        self.start_url = (
            f"/orders_api/payment/zarinpal/{self.order.pk}/"
        )
        self.callback_url = (
            "/orders_api/payment/zarinpal/callback/"
        )

    @patch(
        "orders.api.v1.views.request_payment",
        return_value={
            "authority": "A000000000000000000000000000000001",
            "code": 100,
            "message": "Success",
        },
    )
    def test_start_payment_creates_payment_and_converts_toman_to_rial(
        self, mock_request
    ):
        response = self.client.post(self.start_url, {}, format="json")

        self.assertEqual(response.status_code, 201)

        payment = Payment.objects.get(order=self.order)

        self.assertEqual(payment.amount_toman, 12500)
        self.assertEqual(payment.amount_rial, 125000)
        self.assertEqual(payment.status, Payment.STATUS_PENDING)
        self.assertEqual(
            payment.authority,
            "A000000000000000000000000000000001",
        )

        self.assertEqual(response.data["amount_toman"], 12500)
        self.assertEqual(response.data["amount_rial"], 125000)
        self.assertIn("payment_url", response.data)

        mock_request.assert_called_once()

    @patch("orders.api.v1.views.request_payment")
    def test_existing_pending_payment_is_reused(self, mock_request):
        payment = Payment.objects.create(
            order=self.order,
            amount_toman=12500,
            amount_rial=125000,
            authority="EXISTING_AUTHORITY",
            status=Payment.STATUS_PENDING,
        )

        response = self.client.post(self.start_url, {}, format="json")

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["reused"])
        self.assertEqual(response.data["payment_id"], payment.pk)
        self.assertEqual(
            Payment.objects.filter(order=self.order).count(), 1
        )

        mock_request.assert_not_called()

    @patch("orders.api.v1.views.request_payment")
    def test_pending_payment_without_authority_returns_conflict(
        self, mock_request
    ):
        Payment.objects.create(
            order=self.order,
            amount_toman=12500,
            amount_rial=125000,
            status=Payment.STATUS_PENDING,
        )

        response = self.client.post(self.start_url, {}, format="json")

        self.assertEqual(response.status_code, 409)
        self.assertEqual(
            Payment.objects.filter(order=self.order).count(), 1
        )

        mock_request.assert_not_called()

    @patch("orders.api.v1.views.request_payment")
    def test_already_paid_order_cannot_start_new_payment(
        self, mock_request
    ):
        self.order.status_payment = "Paid"
        self.order.save(update_fields=["status_payment"])

        response = self.client.post(self.start_url, {}, format="json")

        self.assertEqual(response.status_code, 409)
        mock_request.assert_not_called()

    @patch(
        "orders.api.v1.views.request_payment",
        side_effect=ZarinPalError("Gateway unavailable"),
    )
    def test_gateway_error_marks_payment_as_failed(self, mock_request):
        response = self.client.post(self.start_url, {}, format="json")

        self.assertEqual(response.status_code, 502)

        payment = Payment.objects.get(order=self.order)

        self.assertEqual(payment.status, Payment.STATUS_FAILED)
        self.assertIn("Gateway unavailable", payment.gateway_message)

    @patch(
        "orders.api.v1.views.verify_payment",
        return_value={
            "code": 100,
            "ref_id": 987654321,
            "message": "Paid",
        },
    )
    def test_successful_callback_marks_payment_and_order_as_paid(
        self, mock_verify
    ):
        payment = Payment.objects.create(
            order=self.order,
            amount_toman=12500,
            amount_rial=125000,
            authority="SUCCESS_AUTHORITY",
            status=Payment.STATUS_PENDING,
        )

        response = self.client.get(
            self.callback_url,
            {
                "Authority": payment.authority,
                "Status": "OK",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertIn("payment=success", response.url)

        payment.refresh_from_db()
        self.order.refresh_from_db()

        self.assertEqual(payment.status, Payment.STATUS_PAID)
        self.assertEqual(payment.ref_id, "987654321")
        self.assertEqual(payment.gateway_code, 100)
        self.assertIsNotNone(payment.paid_at)
        self.assertEqual(self.order.status_payment, "Paid")

        mock_verify.assert_called_once()

    @patch("orders.api.v1.views.verify_payment")
    def test_cancelled_callback_marks_payment_as_failed(
        self, mock_verify
    ):
        payment = Payment.objects.create(
            order=self.order,
            amount_toman=12500,
            amount_rial=125000,
            authority="CANCELLED_AUTHORITY",
            status=Payment.STATUS_PENDING,
        )

        response = self.client.get(
            self.callback_url,
            {
                "Authority": payment.authority,
                "Status": "NOK",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertIn("payment=failed", response.url)

        payment.refresh_from_db()
        self.order.refresh_from_db()

        self.assertEqual(payment.status, Payment.STATUS_FAILED)
        self.assertEqual(self.order.status_payment, "Not_Paid")

        mock_verify.assert_not_called()

    @patch(
        "orders.api.v1.views.verify_payment",
        return_value={
            "code": -21,
            "message": "Verification failed",
        },
    )
    def test_failed_verification_does_not_mark_order_as_paid(
        self, mock_verify
    ):
        payment = Payment.objects.create(
            order=self.order,
            amount_toman=12500,
            amount_rial=125000,
            authority="FAILED_VERIFY_AUTHORITY",
            status=Payment.STATUS_PENDING,
        )

        response = self.client.get(
            self.callback_url,
            {
                "Authority": payment.authority,
                "Status": "OK",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertIn("payment=failed", response.url)

        payment.refresh_from_db()
        self.order.refresh_from_db()

        self.assertEqual(payment.status, Payment.STATUS_FAILED)
        self.assertEqual(payment.gateway_code, -21)
        self.assertEqual(self.order.status_payment, "Not_Paid")

        mock_verify.assert_called_once()


    @patch(
        "orders.api.v1.views.verify_payment",
        return_value={
            "code": 100,
            "ref_id": 987654322,
            "message": "Paid",
        },
    )
    def test_duplicate_success_callback_is_idempotent(self, mock_verify):
        payment = Payment.objects.create(
            order=self.order,
            amount_toman=12500,
            amount_rial=125000,
            authority="DUPLICATE_CALLBACK_AUTHORITY",
            status=Payment.STATUS_PENDING,
        )

        params = {
            "Authority": payment.authority,
            "Status": "OK",
        }

        first_response = self.client.get(self.callback_url, params)
        second_response = self.client.get(self.callback_url, params)

        self.assertEqual(first_response.status_code, 302)
        self.assertEqual(second_response.status_code, 302)
        self.assertIn("payment=success", second_response.url)

        payment.refresh_from_db()
        self.order.refresh_from_db()

        self.assertEqual(payment.status, Payment.STATUS_PAID)
        self.assertEqual(payment.ref_id, "987654322")
        self.assertEqual(self.order.status_payment, "Paid")
        mock_verify.assert_called_once()

    def test_callback_rejects_payment_when_order_total_changed(self):
        payment = Payment.objects.create(
            order=self.order,
            amount_toman=12500,
            amount_rial=125000,
            authority="AMOUNT_MISMATCH_AUTHORITY",
            status=Payment.STATUS_PENDING,
        )

        # مبلغ رسید پس از ایجاد درخواست پرداخت تغییر کرده است.
        Receipt.objects.filter(pk=self.receipt.pk).update(
            final_price=13000
        )

        with patch("orders.api.v1.views.verify_payment") as mock_verify:
            response = self.client.get(
                self.callback_url,
                {
                    "Authority": payment.authority,
                    "Status": "OK",
                },
            )

        self.assertEqual(response.status_code, 302)
        self.assertIn("payment=failed", response.url)

        payment.refresh_from_db()
        self.order.refresh_from_db()

        self.assertEqual(payment.status, Payment.STATUS_FAILED)
        self.assertEqual(self.order.status_payment, "Not_Paid")
        self.assertIn("amount", payment.gateway_message.lower())
        mock_verify.assert_not_called()

    def test_duplicate_callback_while_verification_is_running_is_not_verified_again(self):
        from django.utils import timezone

        payment = Payment.objects.create(
            order=self.order,
            amount_toman=12500,
            amount_rial=125000,
            authority="VERIFYING_CALLBACK_AUTHORITY",
            status=Payment.STATUS_VERIFYING,
            verification_started_at=timezone.now(),
        )

        with patch("orders.api.v1.views.verify_payment") as mock_verify:
            response = self.client.get(
                self.callback_url,
                {
                    "Authority": payment.authority,
                    "Status": "OK",
                },
            )

        self.assertEqual(response.status_code, 302)
        self.assertIn("payment=processing", response.url)

        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.STATUS_VERIFYING)
        mock_verify.assert_not_called()


    @patch("orders.api.v1.views.verify_payment")
    def test_amount_changed_during_gateway_verification_is_rejected(self, mock_verify):
        payment = Payment.objects.create(
            order=self.order,
            amount_toman=12500,
            amount_rial=125000,
            authority="LATE_AMOUNT_CHANGE_AUTHORITY",
            status=Payment.STATUS_PENDING,
        )

        def change_amount(*args, **kwargs):
            Receipt.objects.filter(pk=self.receipt.pk).update(final_price=13000)
            return {"code": 100, "ref_id": 987654323, "message": "Paid"}

        mock_verify.side_effect = change_amount

        response = self.client.get(
            self.callback_url,
            {"Authority": payment.authority, "Status": "OK"},
        )

        self.assertEqual(response.status_code, 302)
        self.assertIn("payment=failed", response.url)
        payment.refresh_from_db()
        self.order.refresh_from_db()
        self.assertEqual(payment.status, Payment.STATUS_FAILED)
        self.assertEqual(self.order.status_payment, "Not_Paid")
        mock_verify.assert_called_once()


class ZarinPalConcurrentCallbackTests(TransactionTestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(
            username="zarinpal_concurrent_user",
            email="zarinpal-concurrent@example.com",
            password="test12345",
        )
        self.order = Order.objects.create(user=self.user)
        self.receipt = Receipt.objects.create(order=self.order)
        Receipt.objects.filter(pk=self.receipt.pk).update(final_price=12500)
        self.payment = Payment.objects.create(
            order=self.order,
            amount_toman=12500,
            amount_rial=125000,
            authority="CONCURRENT_CALLBACK_AUTHORITY",
            status=Payment.STATUS_PENDING,
        )
        self.callback_url = "/orders_api/payment/zarinpal/callback/"

    def test_second_callback_waits_while_first_verifies(self):
        import threading
        from concurrent.futures import ThreadPoolExecutor
        from django.db import close_old_connections
        from rest_framework.test import APIClient

        verify_started = threading.Event()
        release_verify = threading.Event()

        def fake_verify(payment):
            verify_started.set()
            if not release_verify.wait(timeout=10):
                raise AssertionError("Gateway verification timed out")
            return {"code": 100, "ref_id": 987654324, "message": "Paid"}

        def first_request():
            close_old_connections()
            try:
                return APIClient().get(
                    self.callback_url,
                    {"Authority": self.payment.authority, "Status": "OK"},
                )
            finally:
                close_old_connections()

        with patch(
            "orders.api.v1.views.verify_payment",
            side_effect=fake_verify,
        ) as mocked_verify:
            with ThreadPoolExecutor(max_workers=1) as executor:
                future = executor.submit(first_request)
                try:
                    self.assertTrue(verify_started.wait(timeout=5))
                    second_response = APIClient().get(
                        self.callback_url,
                        {"Authority": self.payment.authority, "Status": "OK"},
                    )
                finally:
                    release_verify.set()

                first_response = future.result(timeout=10)

            self.assertIn("payment=success", first_response.url)
            self.assertIn("payment=processing", second_response.url)
            mocked_verify.assert_called_once()

        self.payment.refresh_from_db()
        self.order.refresh_from_db()
        self.assertEqual(self.payment.status, Payment.STATUS_PAID)
        self.assertEqual(self.order.status_payment, "Paid")


class OrderShipmentAPITests(TestCase):
    def setUp(self):
        from orders.models import Order, OrderItem, Receipt, Shipment

        self.Order = Order
        self.Shipment = Shipment
        self.client = APIClient()
        self.customer = CustomUser.objects.create_user(
            username="shipment_customer",
            email="shipment_customer@example.com",
            password="test12345",
        )
        self.operator = CustomUser.objects.create_user(
            username="shipment_operator",
            email="shipment_operator@example.com",
            password="test12345",
            role="operator",
        )
        self.category = Category.objects.create(name="Shipment Category")
        self.product = Product.objects.create(
            name="Shipment Product",
            brand="Test",
            stock=10,
            stock_remaining=10,
            price=1000,
            category=self.category,
        )
        self.order = Order.objects.create(
            user=self.customer,
            status_buy="processing",
            status_payment="Paid",
            idempotency_key="shipment-order-001",
        )
        OrderItem.objects.create(
            order=self.order, product=self.product, quantity=1
        )
        Receipt.objects.create(order=self.order)
        self.url = f"/orders_api/orders/{self.order.id}/shipment/"

    def test_operator_can_create_and_update_shipment(self):
        self.client.force_authenticate(user=self.operator)

        response = self.client.patch(self.url, {
            "carrier": "پست",
            "tracking_number": "123456789",
            "note": "ارسال عادی",
        }, format="json")

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["shipment"]["tracking_number"], "123456789")

        response = self.client.patch(self.url, {
            "carrier": "تیپاکس",
            "tracking_number": "987654321",
            "note": "ارسال سریع",
        }, format="json")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.Shipment.objects.get(order=self.order).carrier, "تیپاکس")

    def test_customer_cannot_update_shipment(self):
        self.client.force_authenticate(user=self.customer)

        response = self.client.patch(self.url, {
            "carrier": "پست",
            "tracking_number": "123456789",
        }, format="json")

        self.assertEqual(response.status_code, 403)
        self.assertFalse(self.Shipment.objects.filter(order=self.order).exists())

    def test_shipment_requires_carrier_and_tracking_number(self):
        self.client.force_authenticate(user=self.operator)

        response = self.client.patch(self.url, {
            "carrier": "پست",
        }, format="json")

        self.assertEqual(response.status_code, 400)

    def test_order_cannot_be_shipped_without_tracking_information(self):
        self.client.force_authenticate(user=self.operator)

        response = self.client.patch(
            f"/orders_api/orders/{self.order.id}/status/",
            {"status_buy": "shipped"},
            format="json",
        )

        self.assertEqual(response.status_code, 409)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status_buy, "processing")

    def test_order_history_includes_shipment_information(self):
        self.Shipment.objects.create(
            order=self.order,
            carrier="پست",
            tracking_number="TRACK-123",
        )
        self.client.force_authenticate(user=self.customer)

        response = self.client.get("/orders_api/history/")

        self.assertEqual(response.status_code, 200)
        order_data = response.data["orders"][0]
        self.assertEqual(order_data["shipment"]["carrier"], "پست")
        self.assertEqual(order_data["shipment"]["tracking_number"], "TRACK-123")
