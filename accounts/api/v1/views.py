from django.contrib.auth import login, logout
from django.shortcuts import get_object_or_404
from rest_framework import viewsets, status
from rest_framework.generics import GenericAPIView
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from core.permissions import *
from .serializer import *
from ...otp_redis import generate_otp


class VerifyOtpAPIView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        email = request.data.get("email")
        otp = request.data.get("otp")

        if not email or not otp:
            return Response({"message": "ایمیل و کد OTP اجباری هستند."}, status=status.HTTP_400_BAD_REQUEST)

        if verify_otp(email, otp):
            user = CustomUser.objects.filter(email=email).first()
            if user:
                user.is_verified = True
                user.save()
            return Response({"message": "OTP تایید شد."}, status=status.HTTP_200_OK)
        return Response({"message": "کد OTP نامعتبر است."}, status=status.HTTP_400_BAD_REQUEST)


class SignUpAPIView(GenericAPIView):
    permission_classes = [AllowAny]
    serializer_class = SignUpSerializer

    def post(self, request):
        serializer = self.serializer_class(data=request.data)
        if serializer.is_valid():
            user = serializer.save()
            generate_otp(user.email)
            return Response({"message": "Registered successfully"}, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class SignInPassAPIView(APIView):
    serializer_class = SignInPassSerializer
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = self.serializer_class(data=request.data)
        if serializer.is_valid():
            user = serializer.validated_data["user"]
            token = serializer.validated_data["token"]
            user.backend = 'accounts.backends.EmailBackend'
            login(request, user)
            return Response({"message": "Login successful.", "token": token}, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_401_UNAUTHORIZED)


class SendOtpAPIView(APIView):
    serializer_class = SendOtpSerializer
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = self.serializer_class(data=request.data)
        if serializer.is_valid():
            email = serializer.validated_data['email']
            generate_otp(email)
            return Response({"detail": "کد OTP به ایمیل شما ارسال شد."}, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class SignInOtpAPIView(APIView):
    serializer_class = SignInOtpSerializer
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = self.serializer_class(data=request.data)
        if serializer.is_valid():
            user = serializer.validated_data["user"]
            token = serializer.validated_data["token"]
            user.backend = 'accounts.backends.OTPBackend'
            login(request, user)
            return Response({"message": "Login successful.", "token": token}, status=status.HTTP_200_OK)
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
    queryset = model.objects.all()
    serializer_class = AddressSerializer


class ProfileAPIView(APIView):
    permission_classes = [IsAuthenticated]
    model = CustomUser
    serializer_class = ProfileSerializer

    def get(self, request):
        model_obj = get_object_or_404(self.model, id=request.user.id)
        serializer = self.serializer_class(model_obj, context={'request': request})
        print(serializer.data)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def patch(self, request):
        user = request.user.id
        model_obj = get_object_or_404(self.model, id=user)
        serializer = self.serializer_class(model_obj, data=request.data, partial=True, context={'request': request})
        if serializer.is_valid():
            serializer.save()
            return Response({'message': 'updated successfully'}, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class AddressAPIView(APIView):
    permission_classes = [IsAuthenticated]
    model = Address
    serializer_class = AddressSerializer

    def get(self, request):
        model_obj = self.model.objects.filter(user=request.user)
        if not model_obj.exists():
            return Response(
                {"detail": "No addresses found for this user."},
                status=status.HTTP_404_NOT_FOUND
            )
        serializer = self.serializer_class(model_obj, many=True, context={'request': request})
        print(serializer.data)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def post(self, request):
        serializer = self.serializer_class(data=request.data)
        if serializer.is_valid():
            serializer.save(user=request.user)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def patch(self, request):
        address_id = request.data.get('id')
        if not address_id:
            return Response({"detail": "Address ID is required."}, status=status.HTTP_400_BAD_REQUEST)
        model_obj = get_object_or_404(self.model, id=address_id, user=request.user)
        serializer = self.serializer_class(model_obj, data=request.data, partial=True, context={'request': request})
        if serializer.is_valid():
            serializer.save()
            return Response({'message': 'Updated successfully', 'data': serializer.data}, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request):
        address_id = request.data.get('id')
        if not address_id:
            return Response( {"detail": "Address ID is required."}, status=status.HTTP_400_BAD_REQUEST)
        address = get_object_or_404(self.model, id=address_id, user=request.user)
        address.delete()
        return Response(
            {"detail": "Address deleted successfully."}, status=status.HTTP_200_OK)