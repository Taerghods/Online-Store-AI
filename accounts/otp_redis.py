import redis
import random
import string
from datetime import timedelta
from django.conf import settings

redis_client = redis.StrictRedis(host=settings.REDIS_HOST, port=settings.REDIS_PORT, db=settings.REDIS_DB)

def generate_otp(email):
    otp = ''.join(random.choices(string.digits, k=4))
    redis_client.setex(f"otp:{email}", timedelta(minutes=10), otp)
    return otp

def verify_otp(email, otp):
    stored_otp = redis_client.get(f"otp:{email}")
    if stored_otp is None:
        return False
    return stored_otp.decode() == otp
