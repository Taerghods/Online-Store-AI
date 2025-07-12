from celery import shared_task
from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.conf import settings
from datetime import timedelta
from django.utils.timezone import now
from accounts.models import CustomUser


@shared_task
def send_otp_task(email, otp):
    html_content = render_to_string('email_template.html', {'otp': otp})
    try:
        send_mail(
            f'Your OTP Code {otp}',
            '',
            html_message=html_content,
            from_email=settings.EMAIL_HOST_USER,
            recipient_list=[email],
            fail_silently=False,
        )
        return f"OTP sent to {email}"
    except Exception as e:
        return f"Error sending email: {str(e)}"


@shared_task
def delete_inactive_users():
    """Delete users who haven't activated their account within 3 days"""
    three_days_ago = now() - timedelta(days=3)
    inactive_users = CustomUser.objects.filter(
        is_active=False,
        date_joined__lte=three_days_ago
    )
    inactive_users.delete()