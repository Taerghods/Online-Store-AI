from django.test import TestCase
from .models import CustomUser, Address
from .otp_service import generate_and_store_otp, verify_otp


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