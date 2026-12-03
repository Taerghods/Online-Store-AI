import json
from rest_framework.exceptions import ValidationError
from django.contrib.auth import login, logout
from django.shortcuts import get_object_or_404
from rest_framework import viewsets, status
from rest_framework.generics import GenericAPIView
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from django.db import transaction
from orders.models import Cart
from products.models import Product
from .serializer import *
from ...otp_redis import generate_otp, verify_otp
from ...redis_client import redis_client
from accounts.tasks import send_otp_task


def merge_guest_cart(request, user):
    cart_cookie = request.COOKIES.get("cart")

    if not cart_cookie:
        return True

    try:
        guest_items = json.loads(cart_cookie)

        if not isinstance(guest_items, list):
            return False

        with transaction.atomic():
            for item in guest_items:
                if not isinstance(item, dict):
                    raise ValueError

                product_id = item.get("product_id")
                quantity = item.get("quantity")

                if not isinstance(quantity, int) or isinstance(quantity, bool) or quantity < 1:
                    raise ValueError

                product = Product.objects.get(pk=product_id)
                cart_item, created = Cart.objects.get_or_create(user=user, product=product, defaults={"quantity": quantity})

                if not created:
                    cart_item.quantity += quantity
                    cart_item.save()

        return True

    except (ValueError, TypeError, Product.DoesNotExist, ValidationError, json.JSONDecodeError):
        return False


class VerifyOtpAPIView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        email = request.data.get("email")
        otp = request.data.get("otp")

        if not email or not otp:
            return Response({"message": "ایمیل و کد OTP اجباری هستند."}, status=status.HTTP_400_BAD_REQUEST)

        # بررسی صحت OTP
        if verify_otp(email, otp):
            user_data = redis_client.get(f'signup_data_{email}')   # دریافت اطلاعات کاربر از کش

            if not user_data:
                return Response({"message": "زمان تأیید OTP به پایان رسیده است. لطفاً مجدداً ثبت‌نام کنید."}, status=status.HTTP_400_BAD_REQUEST)


            user_data = json.loads(user_data)     # تبدیل JSON ذخیره‌شده در Redis به dict
            user = SignUpSerializer(data=user_data)        # ساخت کاربر در دیتابیس

            if user.is_valid():
                user.save(is_active=True, is_verified=True)

                # پاک کردن اطلاعات موقت
                redis_client.delete(f'signup_data_{email}')

                return Response({"message": "حساب کاربری با موفقیت ایجاد شد."}, status=status.HTTP_201_CREATED)

            return Response(user.errors, status=status.HTTP_400_BAD_REQUEST)

        return Response({"message": "کد OTP نامعتبر است."}, status=status.HTTP_400_BAD_REQUEST)


class SignUpAPIView(GenericAPIView):
    permission_classes = [AllowAny]
    serializer_class = SignUpSerializer

    def post(self, request):
        email = request.data.get('email')

        # اگر ثبت‌نام قبلی در Redis وجود دارد، فقط OTP جدید ارسال کن
        if email and redis_client.get(f'signup_data_{email}'):
            otp = generate_otp(email)

            if otp is None:
                return Response({"message": "لطفاً ۶۰ ثانیه برای درخواست مجدد کد صبر کنید."}, status=status.HTTP_429_TOO_MANY_REQUESTS)

            redis_client.expire(f'signup_data_{email}', 600)
            send_otp_task.delay(email, otp)

            return Response({"message": "کد OTP جدید ارسال شد.", "email": email}, status=status.HTTP_200_OK)

        # ثبت‌نام اولیه
        serializer = self.serializer_class(data=request.data)

        if serializer.is_valid():
            user_data = serializer.validated_data
            email = user_data['email']

            # تولید OTP
            otp = generate_otp(email)
            if otp is None:
                return Response({"message": "لطفاً ۶۰ ثانیه برای درخواست مجدد کد صبر کنید."}, status=status.HTTP_429_TOO_MANY_REQUESTS)
            redis_client.set(f'signup_data_{email}', json.dumps(dict(user_data)), ex=600)

            # ارسال ایمیل پس از ذخیره اطلاعات
            send_otp_task.delay(email, otp)

            return Response({"message": "لطفاً کد OTP ارسال شده به ایمیل خود را وارد کنید.", "email": email}, status=status.HTTP_200_OK)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class SignInPassAPIView(APIView):
    serializer_class = SignInPassSerializer
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = self.serializer_class(data=request.data)
        if serializer.is_valid():
            user = serializer.validated_data["user"]
            token = serializer.validated_data["token"]

            if not merge_guest_cart(request, user):
                return Response({"detail": "انتقال سبد خرید ممکن نشد؛ موجودی محصولات را بررسی کنید."}, status=status.HTTP_400_BAD_REQUEST)

            user.backend = 'accounts.backends.EmailBackend'
            login(request, user)

            response = Response({"message": "Login successful.", "token": token}, status=status.HTTP_200_OK)

            if request.COOKIES.get("cart"):
                response.delete_cookie("cart", samesite="Lax")

            return response
        return Response(serializer.errors, status=status.HTTP_401_UNAUTHORIZED)


class SendOtpAPIView(APIView):
    serializer_class = SendOtpSerializer
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = self.serializer_class(data=request.data)
        if serializer.is_valid():
            email = serializer.validated_data['email']
            otp = generate_otp(email)

            if otp is None:
                return Response({"detail": "لطفاً ۶۰ ثانیه برای درخواست مجدد کد صبر کنید."}, status=429)

            send_otp_task.delay(email, otp)

            return Response({"detail": "کد OTP به ایمیل شما ارسال شد."}, status=200)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class SignInOtpAPIView(APIView):
    serializer_class = SignInOtpSerializer
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = self.serializer_class(data=request.data)
        if serializer.is_valid():
            user = serializer.validated_data["user"]
            token = serializer.validated_data["token"]
            if not merge_guest_cart(request, user):
                return Response({"detail": "انتقال سبد خرید ممکن نشد؛ موجودی محصولات را بررسی کنید."}, status=status.HTTP_400_BAD_REQUEST)

            user.backend = 'accounts.backends.OTPBackend'
            login(request, user)

            response = Response({"message": "Login successful.", "token": token}, status=status.HTTP_200_OK)

            if request.COOKIES.get("cart"):
                response.delete_cookie("cart", samesite="Lax")

            return response
        return Response(serializer.errors, status=status.HTTP_401_UNAUTHORIZED)


class SignOutAPIView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = SignOutSerializer

    def post(self, request, *args, **kwargs):
        logout(request)
        return Response({'message': 'User logged out successfully.'}, status=status.HTTP_200_OK)


# ====================================


class CustomUserModelViewSet(viewsets.ModelViewSet):
    model = CustomUser
    queryset = model.objects.all()
    serializer_class = CustomUserSerializer


class AddressModelViewSet(viewsets.ModelViewSet):
    model = Address
    queryset = Address.objects.all()
    serializer_class = AddressSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Address.objects.filter(user=self.request.user)


class ProfileAPIView(APIView):
    permission_classes = [IsAuthenticated]
    model = CustomUser
    serializer_class = ProfileSerializer

    def get(self, request):
        model_obj = get_object_or_404(self.model, id=request.user.id)
        serializer = self.serializer_class(model_obj, context={'request': request})
        return Response(serializer.data, status=status.HTTP_200_OK)

    def patch(self, request):
        user = request.user.id
        model_obj = get_object_or_404(self.model, id=user)
        serializer = self.serializer_class(model_obj, data=request.data, partial=True, context={'request': request})
        if serializer.is_valid():
            serializer.save()
            return Response({'message': 'updated successfully', 'data': serializer.data}, status=status.HTTP_200_OK)
        return Response({'message': 'خطا در به‌روزرسانی اطلاعات', 'errors': serializer.errors}, status=status.HTTP_400_BAD_REQUEST)


# class AddressAPIView(APIView):
#     permission_classes = [IsAuthenticated]
#     model = Address
#     serializer_class = AddressSerializer
#
#     def get(self, request):
#         model_obj = self.model.objects.filter(user=request.user)
#         if not model_obj.exists():
#             return Response(
#                 {"detail": "No addresses found for this user."},
#                 status=status.HTTP_404_NOT_FOUND
#             )
#         serializer = self.serializer_class(model_obj, many=True, context={'request': request})
#         return Response(serializer.data, status=status.HTTP_200_OK)
#
#     def post(self, request):
#         # چک کردن اینکه آیا آدرس جدید تکراری نیست
#         serializer = self.serializer_class(data=request.data, context={'request': request})
#         if serializer.is_valid():
#             serializer.save(user=request.user)
#             return Response(serializer.data, status=status.HTTP_201_CREATED)
#         return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
#
#     def patch(self, request):
#         address_id = request.data.get('id')
#         if not address_id:
#             return Response({"detail": "Address ID is required."}, status=status.HTTP_400_BAD_REQUEST)
#         model_obj = get_object_or_404(self.model, id=address_id, user=request.user)
#         serializer = self.serializer_class(model_obj, data=request.data, partial=True, context={'request': request})
#         if serializer.is_valid():
#             serializer.save()
#             return Response({'message': 'Updated successfully', 'data': serializer.data}, status=status.HTTP_200_OK)
#         return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
#
#     def delete(self, request):
#         address_id = request.data.get('id')
#         if not address_id:
#             return Response( {"detail": "Address ID is required."}, status=status.HTTP_400_BAD_REQUEST)
#         address = get_object_or_404(self.model, id=address_id, user=request.user)
#         address.delete()
#         return Response(
#             {"detail": "Address deleted successfully."}, status=status.HTTP_200_OK)