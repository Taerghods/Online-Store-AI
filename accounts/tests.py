from django.test import TestCase
from .models import CustomUser, Address
from .otp_service import generate_and_store_otp, verify_otp

class CustomUserTest(TestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(username='testuser', email='test@example.com', password='test123')

    def test_user_creation(self):
        self.assertEqual(self.user.email, 'test@example.com')
        self.assertTrue(self.user.check_password('test123'))

    def test_otp_generation_and_verification(self):
        otp = generate_and_store_otp(self.user.id)
        self.assertTrue(verify_otp(self.user.id, otp))
        self.assertFalse(verify_otp(self.user.id, 'wrongotp'))

class AddressTest(TestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(username='testuser', email='test@example.com', password='test123')
        self.address = Address.objects.create(user=self.user, title='Home', street='Main St', city='Tehran', postal_code='12345')

    def test_address_creation(self):
        self.assertEqual(self.address.title, 'Home')
        self.assertEqual(self.address.user, self.user)