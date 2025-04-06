from django.test import TestCase, Client
from rest_framework.test import APIClient
from .models import *
from accounts.models import CustomUser
from products.models import Product, Category

class CartOrderTest(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = CustomUser.objects.create_user(username='testuser', email='test@example.com', password='test123')
        self.category = Category.objects.create(name='Electronics')
        self.product = Product.objects.create(name='Phone', brand='Samsung', stock=10, price=500, category=self.category)
        self.client.force_authenticate(user=self.user)

    def test_add_to_cart(self):
        response = self.client.post('/cart/add/', {'product_id': self.product.id, 'quantity': 2}, format='json')
        self.assertEqual(response.status_code, 201)
        # cart = Cart.objects.get(user=self.user)
        # self.assertEqual(cart.items.first().quantity, 2)

    def test_checkout(self):
        # Order_item.objects.create(cart=Cart.objects.create(user=self.user), product=self.product, quantity=1)
        response = self.client.post('/checkout/', {'address_id': None}, format='json')
        self.assertEqual(response.status_code, 201)
        order = Order.objects.get(user=self.user)
        self.assertEqual(order.total_price, 500)