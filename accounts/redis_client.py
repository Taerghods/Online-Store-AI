import redis
from decouple import config


redis_client = redis.Redis(
    host=config("REDIS_HOST", default="localhost"),
    port=config("REDIS_PORT", default=6379, cast=int),
    password=config("REDIS_PASSWORD", default="") or None,
    db=config("REDIS_OTP_DB", default=3, cast=int),
    decode_responses=True,
    socket_connect_timeout=5,
    socket_timeout=5,
    health_check_interval=30,
    retry_on_timeout=True,
)
