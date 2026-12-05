from django.test import TestCase
from rest_framework.exceptions import ValidationError
from accounts.models import CustomUser
from products.models import Category, Product
from orders.models import Order, OrderItem


class OrderItemInventoryTests(TestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(
            username="inventory-user",
            email="inventory@example.com",
            password="Strong-test-password-123",
        )
        self.category = Category.objects.create(name="Inventory test")
        self.product = Product.objects.create(
            name="Test product",
            brand="Test brand",
            stock=5,
            stock_remaining=5,
            price=1000,
            category=self.category,
        )
        self.order = Order.objects.create(user=self.user)

    def test_create_reserves_stock(self):
        item = OrderItem.objects.create(
            order=self.order, product=self.product, quantity=2
        )
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_remaining, 3)
        self.assertGreater(item.discounted_price, 0)

    def test_insufficient_stock_does_not_change_inventory(self):
        with self.assertRaises(ValidationError):
            OrderItem.objects.create(
                order=self.order, product=self.product, quantity=6
            )
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_remaining, 5)
        self.assertFalse(OrderItem.objects.filter(order=self.order).exists())
        from orders.models import InventoryTransaction
        self.assertFalse(InventoryTransaction.objects.filter(order=self.order).exists())

    def test_increasing_quantity_reserves_only_the_delta(self):
        item = OrderItem.objects.create(
            order=self.order, product=self.product, quantity=2
        )
        item.quantity = 4
        item.save()
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_remaining, 1)

    def test_decreasing_quantity_releases_the_delta(self):
        item = OrderItem.objects.create(
            order=self.order, product=self.product, quantity=3
        )
        item.quantity = 1
        item.save()
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_remaining, 4)

    def test_delete_restores_stock_exactly_once(self):
        item = OrderItem.objects.create(
            order=self.order, product=self.product, quantity=2
        )
        item.delete()
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_remaining, 5)

    def test_zero_stock_is_not_reset_on_product_save(self):
        self.product.stock_remaining = 0
        self.product.save()
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_remaining, 0)

    def test_deleting_order_releases_reserved_stock_before_cascade(self):
        OrderItem.objects.create(
            order=self.order, product=self.product, quantity=2
        )

        order_id = self.order.pk
        self.order.delete()

        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_remaining, 5)
        self.assertFalse(Order.objects.filter(pk=order_id).exists())
        from orders.models import InventoryTransaction
        ledger_entry = InventoryTransaction.objects.get(
            product=self.product,
            transaction_type=InventoryTransaction.TYPE_RESERVATION_RELEASE,
        )
        self.assertEqual(ledger_entry.quantity_delta, 2)
        self.assertEqual(ledger_entry.balance_after, 5)

    def test_inventory_ledger_records_reservation_and_release(self):
        from orders.models import InventoryTransaction

        item = OrderItem.objects.create(
            order=self.order, product=self.product, quantity=2
        )
        item.quantity = 1
        item.save()

        entries = list(
            InventoryTransaction.objects.filter(order=self.order)
            .order_by("id")
        )
        self.assertEqual([entry.quantity_delta for entry in entries], [-2, 1])
        self.assertEqual([entry.balance_after for entry in entries], [3, 4])
        self.assertEqual(
            [entry.transaction_type for entry in entries],
            [
                InventoryTransaction.TYPE_RESERVATION,
                InventoryTransaction.TYPE_RESERVATION_RELEASE,
            ],
        )

    def test_inventory_ledger_entries_are_immutable(self):
        from orders.models import InventoryTransaction

        OrderItem.objects.create(
            order=self.order, product=self.product, quantity=1
        )
        entry = InventoryTransaction.objects.get(order=self.order)
        entry.quantity_delta = -99
        with self.assertRaises(ValidationError):
            entry.save()
        with self.assertRaises(ValidationError):
            entry.delete()
