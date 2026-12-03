from datetime import timedelta

from django.test import TestCase
from django.utils.timezone import now
from rest_framework import status
from rest_framework.test import APIRequestFactory, force_authenticate

from accounts.models import Address, CustomUser
from orders.models import DiscountCode, Order, Receipt
from orders.api.v1.views import CheckoutView
from products.models import Category, Product


class DiscountCheckoutTests(TestCase):
    def setUp(self):
        self.factory = APIRequestFactory()
        self.user = CustomUser.objects.create_user(
            username="coupon-customer",
            email="coupon-customer@example.com",
            password="Strong-test-password-123",
        )
        self.other_user = CustomUser.objects.create_user(
            username="other-coupon-customer",
            email="other-coupon@example.com",
            password="Strong-test-password-123",
        )

        category = Category.objects.create(name="Coupon test")
        self.product = Product.objects.create(
            name="Coupon product",
            brand="Test",
            stock=10,
            stock_remaining=10,
            price=1000,
            category=category,
        )

        self.coupon = DiscountCode.objects.create(
            code="TEST20",
            discount=20,
            expires_at=now() + timedelta(days=5),
        )

    def checkout(self, user=None, code="TEST20", key="coupon-test-1"):
        request = self.factory.post(
            "/orders/checkout/",
            {
                "cart_items": [
                    {"product_id": self.product.pk, "quantity": 1}
                ],
                "discount_code": code,
                "new_address": {
                    "province": "تهران",
                    "city": "تهران",
                    "street": "خیابان تست",
                    "zip_code": "1234567890",
                },
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY=key,
        )
        force_authenticate(request, user=user or self.user)
        return CheckoutView.as_view()(request)

    def add_coupon_usage(self, user):
        order = Order.objects.create(user=user)
        return Receipt.objects.create(
            order=order,
            discount_code=self.coupon,
        )

    def test_assigned_customer_can_use_coupon(self):
        self.coupon.assigned_users.add(self.user)

        response = self.checkout()

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        receipt = Receipt.objects.get(order__user=self.user)
        self.assertEqual(receipt.discount_code_id, self.coupon.pk)
        self.assertEqual(receipt.discount_amount, 200)

    def test_unassigned_customer_cannot_use_assigned_coupon(self):
        self.coupon.assigned_users.add(self.other_user)

        response = self.checkout()

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(Order.objects.filter(user=self.user).exists())
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_remaining, 10)

    def test_global_usage_limit_is_enforced(self):
        self.coupon.max_uses = 1
        self.coupon.save()
        self.add_coupon_usage(self.other_user)

        response = self.checkout()

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(Order.objects.filter(user=self.user).exists())
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_remaining, 10)

    def test_per_user_usage_limit_is_enforced(self):
        self.coupon.max_uses_per_user = 1
        self.coupon.save()
        self.add_coupon_usage(self.user)

        response = self.checkout()

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            Order.objects.filter(user=self.user).count(), 1
        )
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_remaining, 10)

    def test_minimum_order_amount_is_enforced(self):
        self.coupon.min_order_amount = 1001
        self.coupon.save()

        response = self.checkout()

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(Order.objects.filter(user=self.user).exists())
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_remaining, 10)

    def test_same_coupon_can_be_used_in_multiple_invoices(self):
        self.coupon.max_uses = 2
        self.coupon.save()

        first_response = self.checkout(
            user=self.user, key="coupon-multiple-1"
        )
        second_response = self.checkout(
            user=self.other_user, key="coupon-multiple-2"
        )

        self.assertEqual(first_response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(second_response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(
            Receipt.objects.filter(discount_code=self.coupon).count(), 2
        )

    def test_cancelling_order_releases_coupon_usage_capacity(self):
        from orders.api.v1.views import OrderCancelView

        self.coupon.max_uses = 1
        self.coupon.save()

        first_response = self.checkout(key="coupon-cancel-1")
        self.assertEqual(first_response.status_code, status.HTTP_201_CREATED)

        first_order = Order.objects.get(user=self.user)
        cancel_request = self.factory.post(
            f"/orders/orders/{first_order.pk}/cancel/"
        )
        force_authenticate(cancel_request, user=self.user)
        cancel_response = OrderCancelView.as_view()(
            cancel_request, order_id=first_order.pk
        )

        self.assertEqual(cancel_response.status_code, status.HTTP_200_OK)
        first_order.refresh_from_db()
        self.assertEqual(first_order.status_buy, "cancelled")

        second_response = self.checkout(
            user=self.other_user, key="coupon-cancel-2"
        )
        self.assertEqual(second_response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(
            Receipt.objects.filter(
                discount_code=self.coupon,
                order__status_buy__in=("pending", "processing", "shipped", "delivered"),
            ).count(),
            1,
        )

