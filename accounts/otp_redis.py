from django.core.cache import cache
from datetime import timedelta
import random
import string
from .tasks import send_otp_task


def generate_otp(email):
    otp = ''.join(random.choices(string.digits, k=4))
    cache.setex(f"otp:{email}", timedelta(minutes=10), otp)
    send_otp_task.delay(email)
    return otp

def verify_otp(email, otp):
    stored_otp = cache.get(f"otp:{email}")
    if stored_otp is None:
        return False
    return stored_otp == otp