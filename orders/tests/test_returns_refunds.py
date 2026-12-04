from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIRequestFactory, force_authenticate

from accounts.models import CustomUser
from products.models import Category, Product
from orders.models import (
    Order,
    OrderItem,
    Receipt,
    Payment,
    ReturnRequest,
    ReturnRequestItem,
    Refund,
)
from orders.api.v1.views import (
    OrderReturnRequestView,
    ReturnRequestReviewView,
    ReturnRequestReceiveView,
    RefundStatusUpdateView,
)


class ReturnRefundAPITests(TestCase):
    def setUp(self):
        self.factory = APIRequestFactory()

        self.customer = CustomUser.objects.create_user(
            username="return-customer",
            email="return-customer@example.com",
            password="Strong-test-password-123",
        )
        self.operator = CustomUser.objects.create_user(
            username="return-operator",
            email="return-operator@example.com",
            password="Strong-test-password-123",
        )
        self.operator.role = "operator"
        self.operator.save(update_fields=["role"])

        self.supervisor = CustomUser.objects.create_user(
            username="return-supervisor",
            email="return-supervisor@example.com",
            password="Strong-test-password-123",
        )
        self.supervisor.role = "supervisor"
        self.supervisor.save(update_fields=["role"])

        self.category = Category.objects.create(
            name="Return Test Category",
            slug="return-test-category",
        )
        self.product = Product.objects.create(
            name="Return Test Product",
            brand="Test Brand",
            stock=10,
            stock_remaining=10,
            price=1000,
            category=self.category,
        )

        self.order = Order.objects.create(
            user=self.customer,
            status_buy="pending",
            status_payment="Not_Paid",
        )
        self.order_item = OrderItem.objects.create(
            order=self.order,
            product=self.product,
            quantity=2,
        )
        self.order.status_buy = "delivered"
        self.order.status_payment = "Paid"
        self.order.save(update_fields=["status_buy", "status_payment"])
        self.receipt = Receipt.objects.create(order=self.order)
        self.payment = Payment.objects.create(
            order=self.order,
            amount_toman=2000,
            amount_rial=20000,
            status=Payment.STATUS_PAID,
        )

    def call_api(self, view, method, user, path, data=None, **kwargs):
        request_method = getattr(self.factory, method.lower())
        request = request_method(path, data or {}, format="json")
        force_authenticate(request, user=user)
        return view.as_view()(request, **kwargs)

    def create_return_request(self, quantity=1):
        return_request = ReturnRequest.objects.create(
            order=self.order,
            reason="محصول نامناسب",
        )
        return_item = ReturnRequestItem.objects.create(
            return_request=return_request,
            order_item=self.order_item,
            requested_quantity=quantity,
        )
        return return_request, return_item

    def test_customer_can_create_return_for_delivered_paid_order(self):
        response = self.call_api(
            OrderReturnRequestView,
            "post",
            self.customer,
            "/orders/returns/",
            {
                "reason": "محصول نامناسب",
                "items": [{
                    "order_item_id": self.order_item.pk,
                    "quantity": 1,
                }],
            },
            order_id=self.order.pk,
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(
            ReturnRequest.objects.filter(order=self.order).count(), 1
        )

    def test_undelivered_order_cannot_be_returned(self):
        self.order.status_buy = "processing"
        self.order.save(update_fields=["status_buy"])

        response = self.call_api(
            OrderReturnRequestView,
            "post",
            self.customer,
            "/orders/returns/",
            {
                "reason": "محصول نامناسب",
                "items": [{
                    "order_item_id": self.order_item.pk,
                    "quantity": 1,
                }],
            },
            order_id=self.order.pk,
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(ReturnRequest.objects.filter(order=self.order).exists())

    def test_customer_cannot_request_more_than_purchased_quantity(self):
        response = self.call_api(
            OrderReturnRequestView,
            "post",
            self.customer,
            "/orders/returns/",
            {
                "reason": "مرجوعی",
                "items": [{
                    "order_item_id": self.order_item.pk,
                    "quantity": 3,
                }],
            },
            order_id=self.order.pk,
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(ReturnRequest.objects.filter(order=self.order).exists())

    def test_supervisor_cannot_review_return_request(self):
        return_request, _ = self.create_return_request()

        response = self.call_api(
            ReturnRequestReviewView,
            "patch",
            self.supervisor,
            "/returns/review/",
            {"action": "approve"},
            return_id=return_request.pk,
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_complete_manual_return_refund_workflow(self):
        return_request, return_item = self.create_return_request(quantity=1)

        review_response = self.call_api(
            ReturnRequestReviewView,
            "patch",
            self.operator,
            "/returns/review/",
            {"action": "approve", "note": "تأیید مرجوعی"},
            return_id=return_request.pk,
        )
        self.assertEqual(review_response.status_code, status.HTTP_200_OK)

        self.product.refresh_from_db()
        stock_before_receive = self.product.stock_remaining

        receive_response = self.call_api(
            ReturnRequestReceiveView,
            "post",
            self.operator,
            "/returns/receive/",
            {
                "items": [{
                    "return_item_id": return_item.pk,
                    "accepted_quantity": 1,
                }],
            },
            return_id=return_request.pk,
        )

        self.assertEqual(receive_response.status_code, status.HTTP_201_CREATED)

        self.product.refresh_from_db()
        self.assertEqual(
            self.product.stock_remaining,
            stock_before_receive + 1,
        )

        refund = Refund.objects.get(return_request=return_request)
        self.assertEqual(refund.amount_toman, 1000)
        self.assertEqual(refund.status, Refund.STATUS_PENDING)

        refund_response = self.call_api(
            RefundStatusUpdateView,
            "patch",
            self.operator,
            "/refunds/status/",
            {
                "status": Refund.STATUS_PAID,
                "reference": "MANUAL-TEST-1001",
            },
            refund_id=refund.pk,
        )

        self.assertEqual(refund_response.status_code, status.HTTP_200_OK)

        refund.refresh_from_db()
        return_request.refresh_from_db()

        self.assertEqual(refund.status, Refund.STATUS_PAID)
        self.assertEqual(refund.reference, "MANUAL-TEST-1001")
        self.assertEqual(refund.processed_by, self.operator)
        self.assertEqual(return_request.status, ReturnRequest.STATUS_COMPLETED)

    def test_paid_refund_cannot_be_changed_again(self):
        return_request, _ = self.create_return_request()
        refund = Refund.objects.create(
            return_request=return_request,
            payment=self.payment,
            amount_toman=500,
            amount_rial=5000,
            method=Refund.METHOD_MANUAL,
            status=Refund.STATUS_PAID,
            reference="ALREADY-PAID",
        )

        response = self.call_api(
            RefundStatusUpdateView,
            "patch",
            self.operator,
            "/refunds/status/",
            {
                "status": Refund.STATUS_FAILED,
                "reference": "CHANGE-ATTEMPT",
            },
            refund_id=refund.pk,
        )

        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
        refund.refresh_from_db()
        self.assertEqual(refund.status, Refund.STATUS_PAID)
        self.assertEqual(refund.reference, "ALREADY-PAID")

    def test_paid_refund_requires_transfer_reference(self):
        return_request, _ = self.create_return_request()
        refund = Refund.objects.create(
            return_request=return_request,
            payment=self.payment,
            amount_toman=500,
            amount_rial=5000,
            method=Refund.METHOD_MANUAL,
        )

        response = self.call_api(
            RefundStatusUpdateView,
            "patch",
            self.operator,
            "/refunds/status/",
            {"status": Refund.STATUS_PAID},
            refund_id=refund.pk,
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        refund.refresh_from_db()
        self.assertEqual(refund.status, Refund.STATUS_PENDING)
