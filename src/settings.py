import os
from datetime import timedelta
from decouple import config
from pathlib import Path


# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent


# Quick-start development settings - unsuitable for production
# See https://docs.djangoproject.com/en/4.2/howto/deployment/checklist/

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = config('SECRET_KEY')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'Online-Store.src.settings')

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = config("DEBUG", default=True, cast=bool)

ALLOWED_HOSTS = config(
    "ALLOWED_HOSTS",
    default="localhost,127.0.0.1",
    cast=lambda value: [host.strip() for host in value.split(",") if host.strip()],
)

# Application definition

INSTALLED_APPS = [
    # 'jazzmin',
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',

    # my app:
    'accounts',
    'products',
    'orders',
    'interaction',
    'core',
    'dashboard',

    # django_app:
    'rest_framework',
    'django_filters',
    'rest_framework.authtoken',
    'rest_framework_simplejwt',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    # 'django.middleware.locale.LocaleMiddleware',    # for Translate
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'src.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [ BASE_DIR / 'templates' ],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'src.wsgi.application'


# Database
# https://docs.djangoproject.com/en/4.2/ref/settings/#databases

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': config('DB_NAME'),
        'USER': config('DB_USER'),
        'PASSWORD': config('DB_PASSWORD'),
        'HOST': config('DB_HOST'),
        'PORT': config('DB_PORT'),
    }
}


# Password validation
# https://docs.djangoproject.com/en/4.2/ref/settings/#auth-password-validators

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]


# Internationalization
# https://docs.djangoproject.com/en/4.2/topics/i18n/

LANGUAGE_CODE = 'en'
LANGUAGES = [
    ('fa', 'Persian'),
    ('en', 'English'),
]
LOCALE_PATHS = [os.path.join(BASE_DIR, 'locale'), ]

TIME_ZONE = 'Asia/Tehran'

USE_I18N = True

USE_TZ = True


# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/4.2/howto/static-files/

STATIC_URL = '/static/'
STATIC_ROOT = os.path.join(BASE_DIR, 'static')

STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    },
}

MEDIA_URL = '/media/'
MEDIA_ROOT = os.path.join(BASE_DIR, 'media')

# Default primary key field type
# https://docs.djangoproject.com/en/4.2/ref/settings/#default-auto-field

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

INTERNAL_IPS = [
    "127.0.0.1",
]

AUTH_USER_MODEL = "accounts.CustomUser"

AUTHENTICATION_BACKENDS = [
    'django.contrib.auth.backends.ModelBackend',
    'accounts.backends.OTPBackend',
    'accounts.backends.EmailBackend',
]

SESSION_ENGINE = 'django.contrib.sessions.backends.db'

REST_FRAMEWORK = {
    'DEFAULT_PERMISSION_CLASSES': [
        # 'rest_framework.permissions.IsAuthenticatedOrReadOnly',
        'rest_framework.permissions.AllowAny',
        # 'rest_framework.permissions.IsAuthenticated',

    ],
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'rest_framework_simplejwt.authentication.JWTAuthentication',
    ],
    'DEFAULT_FILTER_BACKENDS': [
        'django_filters.rest_framework.DjangoFilterBackend',
    ],
}

SIMPLE_JWT = {
    'AUTH_HEADER_TYPES': ('Bearer',),
    'ACCESS_TOKEN_LIFETIME': timedelta(hours=2),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=7),
    # "TOKEN_OBTAIN_SERIALIZER": "accounts.api.v1.serializer.MyTokenObtainPairSerializer",
}

# smtp for otp by email
EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
EMAIL_HOST = config('EMAIL_HOST', default='smtp.gmail.com')
EMAIL_USE_TLS = config('EMAIL_USE_TLS', default=True, cast=bool)
EMAIL_PORT = config('EMAIL_PORT', default=587, cast=int)
EMAIL_HOST_USER = config('EMAIL_HOST_USER', default='')
EMAIL_HOST_PASSWORD = config('EMAIL_HOST_PASSWORD', default='')
DEFAULT_FROM_EMAIL = config(
    'DEFAULT_FROM_EMAIL', default=EMAIL_HOST_USER
)

# SMS is optional until provider credentials are configured.
SMS_PROVIDER = config('SMS_PROVIDER', default='')
KAVENEGAR_API_KEY = config('KAVENEGAR_API_KEY', default='')
KAVENEGAR_SENDER = config('KAVENEGAR_SENDER', default='')



CELERY_BROKER_URL = (
    f"redis://{config('REDIS_HOST', default='localhost')}:"
    f"{config('REDIS_PORT', default=6379)}/1"
)

CELERY_RESULT_BACKEND = (
    f"redis://{config('REDIS_HOST', default='localhost')}:"
    f"{config('REDIS_PORT', default=6379)}/0"
)
CELERY_TIMEZONE = 'Asia/Tehran'
CELERY_ACCEPT_CONTENT = ['json']
CELERY_TASK_SERIALIZER = 'json'
CELERY_RESULT_SERIALIZER = 'json'


# Security settings: development defaults, production enforced via environment.
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"

SECURE_SSL_REDIRECT = config(
    "SECURE_SSL_REDIRECT", default=not DEBUG, cast=bool
)
SESSION_COOKIE_SECURE = config(
    "SESSION_COOKIE_SECURE", default=not DEBUG, cast=bool
)
CSRF_COOKIE_SECURE = config(
    "CSRF_COOKIE_SECURE", default=not DEBUG, cast=bool
)
SECURE_HSTS_SECONDS = config(
    "SECURE_HSTS_SECONDS", default=0, cast=int
)
SECURE_HSTS_INCLUDE_SUBDOMAINS = config(
    "SECURE_HSTS_INCLUDE_SUBDOMAINS", default=False, cast=bool
)
SECURE_HSTS_PRELOAD = config(
    "SECURE_HSTS_PRELOAD", default=False, cast=bool
)

if not DEBUG:
    if SECURE_HSTS_SECONDS < 0:
        raise ValueError("SECURE_HSTS_SECONDS cannot be negative.")
    if not SESSION_COOKIE_SECURE or not CSRF_COOKIE_SECURE:
        raise ValueError("Production requires secure session and CSRF cookies.")

# ZarinPal Payment Gateway
ZARINPAL_SANDBOX = config('ZARINPAL_SANDBOX', default=True, cast=bool)
ZARINPAL_MERCHANT_ID = config('ZARINPAL_MERCHANT_ID', default='')

SITE_URL = config('SITE_URL', default='http://127.0.0.1:8000').rstrip('/')
ZARINPAL_CALLBACK_URL = config(
    'ZARINPAL_CALLBACK_URL',
    default=f'{SITE_URL}/orders_api/payment/zarinpal/callback/',
)

# Production payment configuration must use a public HTTPS callback.
if not DEBUG and not ZARINPAL_SANDBOX:
    if not SITE_URL.startswith('https://'):
        raise ValueError('Production SITE_URL must use HTTPS.')
    if not ZARINPAL_CALLBACK_URL.startswith('https://'):
        raise ValueError('Production ZarinPal callback must use HTTPS.')
    if 'localhost' in ZARINPAL_CALLBACK_URL or '127.0.0.1' in ZARINPAL_CALLBACK_URL:
        raise ValueError('Production callback cannot point to localhost.')
    if not ZARINPAL_MERCHANT_ID:
        raise ValueError('Production ZarinPal Merchant ID is required.')


# in terminal:
# celery -A src worker -l info     تسک های @shared_task دار
# celery -A src beat -l info       تسک های time دار
# celery -A src worker -B -l info      اجرای همزمان worker و beat


# sudo apt install gettext
#OR___> echo 'export PATH="/usr/local/opt/gettext/bin:$PATH"' >> ~/.zshrc
#       source ~/.zshrc
#OR---> echo 'export PATH="/usr/local/opt/gettext/bin:$PATH"' >> ~/.bashrc
#       source ~/.bashrc
# python manage.py makemessages -l fa
# python manage.py compilemessages


# REDIS :
# sudo systemctl start redis-server
# redis-cli ping


# docker compose down -v
# docker compose up -d --build django
# docker compose logs django --tail=50
# docker compose exec django python manage.py makemigrations
# docker compose exec django python manage.py migrate
# docker compose exec django python manage.py createsuperuser
# docker compose restart django
# docker compose exec django python manage.py showmigrations users
# docker compose exec django python manage.py runserver
# docker compose exec -T django python manage.py test -v 2
# http://127.0.0.1:8001/
