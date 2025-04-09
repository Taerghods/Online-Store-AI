from django.contrib.auth.backends import ModelBackend
from django.contrib.auth import get_user_model
import redis
from django.conf import settings
from accounts.models import CustomUser

redis_client = redis.StrictRedis(host=settings.REDIS_HOST, port=settings.REDIS_PORT, db=settings.REDIS_DB)


class OTPBackend(ModelBackend):
    def authenticate(self, request, email=None, otp=None, **kwargs):
        UserModel = get_user_model()
        if email is None or otp is None:
            return None
        try:
            user = UserModel.objects.get(email=email)
            stored_otp = redis_client.get(f"otp_{user.id}")
            if stored_otp and stored_otp.decode() == otp:
                return user
        except UserModel.DoesNotExist:
            return None
        return None


class EmailBackend(ModelBackend):
    def authenticate(self, request, username=None, password=None, **kwargs):
        if username is None or password is None:
            return None
        try:
            user = CustomUser.objects.get(username=username)
            if user.check_password(password):
                return user
        except CustomUser.DoesNotExist:
            return None
        return None