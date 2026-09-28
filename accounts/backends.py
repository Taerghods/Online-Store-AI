from django.contrib.auth.backends import ModelBackend
from django.contrib.auth import get_user_model
from accounts.models import CustomUser
from .redis_client import redis_client


UserModel = get_user_model()


class OTPBackend(ModelBackend):
    def authenticate(self, request, email=None, otp=None, **kwargs):
        if email is None or otp is None:
            return None

        try:
            user = UserModel.objects.get(email=email)
        except UserModel.DoesNotExist:
            return None

        stored_otp = redis_client.get(f"otp:{email}")
        if stored_otp == otp:
            return user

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