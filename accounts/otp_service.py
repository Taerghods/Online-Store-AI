import random
import redis
from django.conf import settings

# اتصال به Redis (تنظیمات رو می‌تونی توی settings.py بذاری)
redis_client = redis.Redis(
    host=settings.REDIS_HOST,  # مثلاً 'localhost'
    port=settings.REDIS_PORT,  # مثلاً 6379
    db=settings.REDIS_DB  # مثلاً 0
)


def generate_and_store_otp(user_id, ttl=300):  # TTL به ثانیه (۵ دقیقه = ۳۰۰ ثانیه)
    # تولید یه کد OTP تصادفی ۶ رقمی
    otp = ''.join([str(random.randint(0, 9)) for _ in range(6)])

    # ذخیره OTP توی Redis با کلید منحصربه‌فرد برای هر کاربر
    redis_key = f"otp_{user_id}"
    redis_client.setex(redis_key, ttl, otp)

    return otp


def verify_otp(user_id, otp_input):
    # بررسی اینکه OTP واردشده با مقدار ذخیره‌شده توی Redis مطابقت داره یا نه
    redis_key = f"otp_{user_id}"
    stored_otp = redis_client.get(redis_key)

    if stored_otp and stored_otp.decode('utf-8') == otp_input:
        # اگر درست بود، OTP رو از Redis حذف کن (اختیاری)
        redis_client.delete(redis_key)
        return True
    return False