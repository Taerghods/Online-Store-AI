from django.core.cache import cache
import random
import string
from .tasks import send_otp_task


def generate_otp(email):
    otp = ''.join(random.choices(string.digits, k=4))
    cache.set(f"otp:{email}", otp, timeout=600)
    send_otp_task.delay(email, otp)
    return otp

def verify_otp(email, otp):
    stored_otp = cache.get(f"otp:{email}")
    if stored_otp is None:
        return False
    return stored_otp == otp