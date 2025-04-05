from rest_framework.views import APIView
from rest_framework.response import Response
from .otp_service import generate_and_store_otp, verify_otp
from django.contrib.auth import get_user_model

User = get_user_model()

class RequestOTPView(APIView):
    def post(self, request):
        email = request.data.get('email')
        try:
            user = User.objects.get(email=email)
            otp = generate_and_store_otp(user.id)
            # اینجا می‌تونی OTP رو مثلاً با ایمیل یا SMS بفرستی
            print(f"OTP for {email}: {otp}")  # برای تست
            return Response({"message": "OTP sent"})
        except User.DoesNotExist:
            return Response({"error": "User not found"}, status=404)

class VerifyOTPView(APIView):
    def post(self, request):
        email = request.data.get('email')
        otp = request.data.get('otp')
        try:
            user = User.objects.get(email=email)
            if verify_otp(user.id, otp):
                # لاگین کاربر یا هر منطق دیگه
                return Response({"message": "OTP verified"})
            return Response({"error": "Invalid OTP"}, status=400)
        except User.DoesNotExist:
            return Response({"error": "User not found"}, status=404)