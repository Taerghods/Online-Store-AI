import random
import string
from .redis_client import redis_client
from .tasks import send_otp_task


def generate_otp(email):
    otp = ''.join(random.choices(string.digits, k=4))
    redis_client.set(f"otp:{email}", otp, ex=600)
    send_otp_task.delay(email, otp)
    return otp

def verify_otp(email, otp):
    stored_otp = redis_client.get(f"otp:{email}")
    if stored_otp is None:
        return False
    if stored_otp == otp:
        redis_client.delete(f"otp:{email}")   #OTP یک‌بارمصرف
        return True
    return False