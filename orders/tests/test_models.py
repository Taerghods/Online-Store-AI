# orders/tests.py
from datetime import timedelta
from django.utils.timezone import now
from rest_framework.exceptions import ValidationError
from django.test import TestCase, Client
from rest_framework.test import APIClient
from orders.models import *
from accounts.models import CustomUser
from products.models import Product, Category

class DiscountCodeTests(TestCase):
    def setUp(self):
        self.discount_code = DiscountCode.objects.create(code="2224", discount=10, expires_at=now() + timedelta(days=5))

    def test_discount_code_creation(self):
        self.assertEqual(self.discount_code.code, "2224")
        self.assertEqual(self.discount_code.discount, 10)

    def test_discount_code_validation(self):
        self.assertTrue(self.discount_code.is_valid())


    def test_assigned_discount_code_is_valid_only_for_assigned_user(self):
        assigned_user = CustomUser.objects.create_user(
            username="assigned-customer", email="assigned@example.com", password="test12345"
        )
        other_user = CustomUser.objects.create_user(
            username="other-customer", email="other@example.com", password="test12345"
        )
        self.discount_code.assigned_users.add(assigned_user)

        self.assertTrue(self.discount_code.is_valid_for_user(assigned_user))
        self.assertFalse(self.discount_code.is_valid_for_user(other_user))

    def test_unassigned_discount_code_is_public(self):
        user = CustomUser.objects.create_user(
            username="public-customer", email="public@example.com", password="test12345"
        )
        self.assertTrue(self.discount_code.is_valid_for_user(user))


class OrderTests(TestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(username='user1', email='user1@gmail.com', password='123')
        self.order = Order.objects.create(user=self.user)

    def test_default_status(self):
        self.assertEqual(self.order.status_buy, 'pending')
        self.assertEqual(self.order.status_payment, 'Not_Paid')

    def test_user_association(self):
        self.assertEqual(self.order.user, self.user)


class OrderItemTests(TestCase):
    def setUp(self):
        self.product = Product.objects.create(
            name="Test Product", brand="Test brand",
            stock=10, stock_remaining=10, price=100
        )
        self.user = CustomUser.objects.create_user(
            username="order-item-user", email="order-item@example.com",
            password="test12345"
        )
        self.order = Order.objects.create(user=self.user)
        self.discount = Discount.objects.create(product=self.product, discount=20)
        self.order_item = OrderItem.objects.create(order=self.order, product=self.product, quantity=2)

    def test_order_item_str(self):
        self.assertEqual(str(self.order_item), "Test Product 2")

    def test_calculate_price_with_discount(self):
        self.assertEqual(self.order_item.calculate_discounted_price(), 160)

    def test_save_updates_price_with_discount(self):
        self.assertEqual(self.order_item.discounted_price, 160)

    def test_save_insufficient_stock(self):
        order_item_invalid = OrderItem(
            order=self.order,
            product=self.product,
            quantity=20  # موجودی  ۱۰ است
        )
        with self.assertRaises(ValidationError):
            order_item_invalid.save()

    def test_save_stock_decreases(self):
        initial_stock = self.product.stock_remaining
        self.order_item.save()
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_remaining, initial_stock - self.order_item.quantity)

    def test_delete_increases_stock(self):
        self.product.refresh_from_db()
        initial_stock = self.product.stock_remaining
        self.order_item.delete()
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_remaining, initial_stock + self.order_item.quantity)

    def test_discount_not_valid(self):
        self.discount.expires_at = now() - timedelta(days=1)
        self.discount.save()
        self.assertEqual(self.order_item.calculate_discounted_price(), 200)

    def test_discount_does_not_exist(self):
        self.discount.delete()
        self.assertEqual(self.order_item.calculate_discounted_price(), 200)


class ReceiptModelTest(TestCase):
    def setUp(self):
        self.product = Product.objects.create(name="Test Product", brand="Test Brand", stock=10, stock_remaining=10, price=100)
        self.discount_code = DiscountCode.objects.create(code="DISCOUNT20", discount=20, is_active=True)
        self.user = CustomUser.objects.create_user(
            username="receipt-user", email="receipt@example.com",
            password="test12345"
        )
        self.order = Order.objects.create(user=self.user)
        self.order_item = OrderItem.objects.create(order=self.order, product=self.product, quantity=2)
        self.receipt = Receipt.objects.create(order=self.order, discount_code=self.discount_code)

    def test_receipt_str(self):
        self.assertEqual(str(self.receipt), f"Receipt for Order {self.order.id} - Total: {self.receipt.total_price}")

    def test_calculate_total_price(self):
        self.assertEqual(self.receipt.calculate_total_price(), 200)

    def test_calculate_final_price_with_discount(self):
        self.assertEqual(self.receipt.calculate_final_price_with_discount(), 160)

    def test_save_sets_total_and_final_price(self):
        self.receipt.save()
        self.assertEqual(self.receipt.total_price, 200)
        self.assertEqual(self.receipt.final_price, 160)

    def test_no_discount_code(self):
        receipt = Receipt.objects.get(order=self.order)
        receipt.discount_code = None
        receipt.save()
        self.assertIsNone(receipt.discount_code)

    def test_discount_code_not_valid(self):
        self.discount_code.is_active = False
        self.discount_code.save()
        self.assertEqual(self.receipt.calculate_final_price_with_discount(), 160)

    def test_invalid_discount_code(self):
        receipt = Receipt.objects.get(order=self.order)
        receipt.discount_code = None
        receipt.save()
        self.assertIsNone(receipt.discount_code)

    def test_receipt_discount_remains_unchanged_after_coupon_expiration(self):
        original_discount = self.receipt.discount_amount
        original_final_price = self.receipt.final_price

        self.discount_code.expires_at = now() - timedelta(days=1)
        self.discount_code.save()

        self.receipt.refresh_from_db()

        self.assertEqual(self.receipt.discount_amount, original_discount)
        self.assertEqual(self.receipt.final_price, original_final_price)
        self.assertEqual(
            self.receipt.calculate_final_price_with_discount(),
            original_final_price,
        )
