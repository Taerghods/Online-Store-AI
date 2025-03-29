from django.test import TestCase
from .models import CustomUser

class UserTestCase(TestCase):
    def test_user_creation(self):
        user = CustomUser.objects.create_user(username='test', email='test@example.com', password='123')
        self.assertEqual(user.email, 'test@example.com')