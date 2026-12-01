import logging
from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail
from django.template.loader import render_to_string
from .otp_redis import delete_otp


logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3, default_retry_delay=30)
def send_otp_task(self, email, otp):
    try:
        html_content = render_to_string(
            "email_template.html",
            {"otp": otp},
        )

        sent_count = send_mail(
            subject="Your OTP Code",
            message="",
            from_email=settings.EMAIL_HOST_USER,
            recipient_list=[email],
            html_message=html_content,
            fail_silently=False,
        )

        if sent_count != 1:
            raise RuntimeError("Email backend did not confirm delivery.")

        logger.info("OTP email accepted by SMTP for %s", email)
        return {"status": "sent", "email": email}

    except Exception as exc:
        logger.exception("Failed to send OTP email to %s", email)

        if self.request.retries < self.max_retries:
            raise self.retry(exc=exc)

        try:
            deleted = delete_otp(email, otp)

            if deleted:
                logger.warning("OTP cleaned up after final email failure for %s", email)
            else:
                logger.info("OTP cleanup skipped because OTP changed for %s", email)

        except Exception:
            logger.exception("Failed to clean up OTP for %s", email)

        raise
