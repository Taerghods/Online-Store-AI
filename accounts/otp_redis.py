import secrets
from .redis_client import redis_client
import redis

OTP_TTL = 180
MAX_ATTEMPTS = 5
RESEND_COOLDOWN = 60

def generate_otp(email):
    cooldown_key = f"otp_cooldown:{email}"

    # جلوگیری از ارسال مجدد تا ۶۰ ثانیه
    allowed = redis_client.set(cooldown_key, "1", ex=RESEND_COOLDOWN, nx=True)
    if not allowed:
        return None

    otp = f"{secrets.randbelow(1_000_000):06d}"
    redis_client.set(f"otp:{email}", otp, ex=OTP_TTL)
    redis_client.set(f"otp_attempts:{email}", 0, ex=OTP_TTL)

    return otp

def verify_otp(email, otp):
    otp_key = f"otp:{email}"
    attempts_key = f"otp_attempts:{email}"
    stored_otp = redis_client.get(otp_key)

    if stored_otp is None:
        return False

    attempts = int(redis_client.get(attempts_key) or 0)
    if attempts >= MAX_ATTEMPTS:
        redis_client.delete(otp_key, attempts_key)
        return False

    if secrets.compare_digest(stored_otp, otp):
        redis_client.delete(otp_key, attempts_key)
        return True

    attempts = redis_client.incr(attempts_key)
    if attempts >= MAX_ATTEMPTS:
        redis_client.delete(otp_key, attempts_key)

    return False

def delete_otp(email, otp):
    otp_key = f"otp:{email}"
    attempts_key = f"otp_attempts:{email}"
    cooldown_key = f"otp_cooldown:{email}"

    with redis_client.pipeline() as pipe:
        try:
            pipe.watch(otp_key, attempts_key, cooldown_key)
            stored_otp = pipe.get(otp_key)

            if stored_otp != otp:
                return False

            pipe.multi()
            pipe.delete(otp_key, attempts_key, cooldown_key)
            pipe.execute()

            return True

        except redis.WatchError:
            return False