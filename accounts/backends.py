from django.contrib.auth.backends import ModelBackend
from django.contrib.auth import get_user_model
import redis

redis_client = redis.Redis(host='localhost', port=6379, db=0)

class OTPBackend(ModelBackend):
    def authenticate(self, request, email=None, otp=None, **kwargs):
        UserModel = get_user_model()
        try:
            user = UserModel.objects.get(email=email)
            stored_otp = redis_client.get(f"otp_{user.id}")
            if stored_otp and stored_otp.decode() == otp:
                return user
        except UserModel.DoesNotExist:
            return None
        return None