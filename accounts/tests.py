from django.test import TestCase
from .models import CustomUser, Address
from .otp_redis import *


class CustomUserTest(TestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(username='user1', email='user1@gmail.com', password='123')

    def test_user_creation(self):
        self.assertEqual(self.user.email, 'user1@gmail.com')
        self.assertTrue(self.user.check_password('123'))

    def test_user_role(self):
        self.assertEqual(self.user.role, 'customer')


class AddressTest(TestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(username='user1', email='user1@gmail.com', password='123')
        self.address = Address.objects.create(user=self.user, province='Kish', city='Kish', street='Ferdosi', zip_code='12345')

    def test_address_creation(self):
        self.assertEqual(self.address.province, 'Kish')
        self.assertEqual(self.address.user, self.user)

class GuestCartMergeTests(TestCase):
    def setUp(self):
        from products.models import Product
        from orders.models import Cart
        self.user = CustomUser.objects.create_user(username="cart_user", email="cart_user@gmail.com", password="123")
        self.product1 = Product.objects.create(name="Product 1", brand="Test", stock=10, stock_remaining=10, price=1000)
        self.product2 = Product.objects.create(name="Product 2", brand="Test", stock=10, stock_remaining=10, price=2000)
        self.Cart = Cart

    def test_merge_guest_cart_with_existing_cart(self):
        import json
        from types import SimpleNamespace
        from accounts.api.v1.views import merge_guest_cart
        self.Cart.objects.create(user=self.user, product=self.product1, quantity=2)
        request = SimpleNamespace(COOKIES={"cart": json.dumps([{"product_id": self.product1.id, "quantity": 3}, {"product_id": self.product2.id, "quantity": 4}])})
        self.assertTrue(merge_guest_cart(request, self.user))
        self.assertEqual(self.Cart.objects.get(user=self.user, product=self.product1).quantity, 5)
        self.assertEqual(self.Cart.objects.get(user=self.user, product=self.product2).quantity, 4)

    def test_insufficient_stock_rolls_back_merge(self):
        import json
        from types import SimpleNamespace
        from accounts.api.v1.views import merge_guest_cart
        request = SimpleNamespace(COOKIES={"cart": json.dumps([{"product_id": self.product1.id, "quantity": 5}, {"product_id": self.product2.id, "quantity": 20}])})
        self.assertFalse(merge_guest_cart(request, self.user))
        self.assertEqual(self.Cart.objects.filter(user=self.user).count(), 0)


class GuestCartLoginAPITests(TestCase):
    def setUp(self):
        import json
        from rest_framework.test import APIClient
        from products.models import Product

        self.client = APIClient()
        self.user = CustomUser.objects.create_user(
            username="login_cart_user",
            email="login_cart@example.com",
            password="123456"
        )
        self.product = Product.objects.create(
            name="Login Cart Product",
            brand="Test",
            stock=10,
            stock_remaining=10,
            price=1000
        )
        self.cart_cookie = json.dumps([
            {"product_id": self.product.id, "quantity": 3}
        ])

    def assert_cart_merged_and_cookie_deleted(self, response):
        from orders.models import Cart

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            Cart.objects.get(user=self.user, product=self.product).quantity,
            3
        )
        self.assertEqual(response.cookies["cart"]["max-age"], 0)

    def test_password_login_merges_guest_cart(self):
        self.client.cookies["cart"] = self.cart_cookie

        response = self.client.post(
            "/accounts_api/SignInPassAPI/",
            {"username": "login_cart_user", "password": "123456"}
        )

        self.assert_cart_merged_and_cookie_deleted(response)

    def test_otp_login_merges_guest_cart(self):
        from unittest.mock import patch

        self.client.cookies["cart"] = self.cart_cookie

        with patch("accounts.api.v1.serializer.verify_otp", return_value=True):
            response = self.client.post(
                "/accounts_api/SignInOtpAPI/",
                {"email": "login_cart@example.com", "otp": "123456"}
            )

        self.assert_cart_merged_and_cookie_deleted(response)
