from django.contrib.auth.backends import ModelBackend
from django.contrib.auth import get_user_model
from django.core.cache import cache
from accounts.models import CustomUser

UserModel = get_user_model()


class OTPBackend(ModelBackend):
    def authenticate(self, request, email=None, otp=None, **kwargs):
        UserModel = get_user_model()
        if email is None or otp is None:
            return None
        try:
            user = UserModel.objects.get(email=email)
            stored_otp = cache.get(f"otp_{user.id}")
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