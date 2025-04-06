from django.test import TestCase
from .models import *


class CategoryTest(TestCase):
    def setup(self):
        self.root = Category.objects.create(name="Root", slug="root",)
        self.child = Category.objects.create(name="Child", slug="child", parent=self.root, is_sub_category=True)

    def test_str_returns_name(self):
        self.assertEqual(str(self.root), "Root")
        self.assertEqual(str(self.child), "Child")


class ProductTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name="Electronics", slug="electronics")
        self.product = Product.objects.create(name="Laptop", brand="Asus", stock=10, price=1000, category=self.category)

    def test_product_creation(self):
        self.assertEqual(self.product.name, "Laptop")
        self.assertEqual(self.product.stock, 10)
        self.assertEqual(self.product.price, 1000)
        self.assertEqual(self.product.category.name, "Electronics")

    def test_product_stock_remaining(self):
        self.assertEqual(self.product.stock_remaining, 10)


class DiscountModelTest(TestCase):
    def setUp(self):
        self.product = Product.objects.create(name="Test Product", price=100)
        self.discount = Discount.objects.create(product=self.product, discount=20,)

    def test_default_expires_at(self):
        self.assertIsNotNone(self.discount.expires_at)
        self.assertEqual(self.discount.expires_at, now() + timedelta(days=30))