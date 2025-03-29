from django.test import TestCase
from .models import *

class ProductTest(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name='Electronics')
        self.product = Product.objects.create(name='Phone', brand='Samsung', description='A phone', stock=10, price=500, category=self.category)

    def test_product_creation(self):
        self.assertEqual(self.product.name, 'Phone')
        self.assertEqual(self.product.category.name, 'Electronics')

    def test_discount_creation(self):
        discount = Discount.objects.create(product=self.product, percent=10, max_discount=50)
        self.assertEqual(discount.percent, 10)

class CouponTest(TestCase):
    def test_coupon_creation(self):
        coupon = Coupon.objects.create(code='SAVE10', discount_amount=10)
        self.assertEqual(coupon.code, 'SAVE10')