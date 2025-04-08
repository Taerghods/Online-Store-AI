from django.contrib.auth import login, logout
from django.shortcuts import get_object_or_404
from rest_framework import viewsets, status
from rest_framework.generics import GenericAPIView
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from .serializer import *
from ...otp_redis import *
from django.template.loader import render_to_string


class SignUpAPIView(GenericAPIView):
    permission_classes = [AllowAny]
    serializer_class = SignUpSerializer

    def post(self, request):
        serializer = self.serializer_class(data=request.data)
        if serializer.is_valid():
            user = serializer.save()
            return Response({"message": "Registered successfully"}, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class SignInPassAPIView(APIView):
    serializer_class = SignInPassSerializer

    def post(self, request):
        serializer = self.serializer_class(data=request.data)
        if serializer.is_valid():
            user = serializer.validated_data["user"]
            token = serializer.validated_data["token"]
            login(request, user)
            return Response({"message": "Login successful.", "token": token}, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_401_UNAUTHORIZED)


class SendOtpAPIView(APIView):
    serializer_class = SendOtpSerializer

    def post(self, request):
        serializer = self.serializer_class(data=request.data)
        if serializer.is_valid():
            email = serializer.validated_data['email']
            otp_code = generate_otp(email)
            html_content = render_to_string('email_template.html', {'otp': otp_code})
            send_mail(
                f'Your OTP Code {otp_code}',
                '',
                html_message=html_content,
                from_email=settings.EMAIL_HOST_USER,
                recipient_list=[email],
                fail_silently=False,
            )
            return Response({"detail": "کد OTP به ایمیل شما ارسال شد."}, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class SignInOtpAPIView(APIView):
    serializer_class = SignInOtpSerializer

    def post(self, request):
        serializer = self.serializer_class(data=request.data)
        if serializer.is_valid():
            user = serializer.validated_data["user"]
            token = serializer.validated_data["token"]
            login(request, user)
            return Response({"message": "Login successful.", "token": token}, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_401_UNAUTHORIZED)


class SignOutAPIView(APIView):
    serializer_class = SignOutSerializer

    def post(self, request, *args, **kwargs):
        logout(request)
        return Response({'message': 'User logged out successfully.'}, status=status.HTTP_200_OK)


# ====================================


class AddressModelViewSet(viewsets.ModelViewSet):
    model = Address
    queryset = model.objects.all()
    serializer_class = AddressSerializer


class CustomUserModelViewSet(viewsets.ModelViewSet):
    model = CustomUser
    queryset = model.objects.all()
    serializer_class = CustomUserSerializer


class UserProfileAPIView(APIView):
    permission_classes = [IsAuthenticated]
    model = CustomUser
    serializer_class = UserProfileSerializer

    def get(self, request):
        model_obj = get_object_or_404(self.model, id=request.user.id)
        serializer = self.serializer_class(model_obj, context={'request': request})
        print(serializer.data)
        return Response(serializer.data, status=status.HTTP_200_OK)


class EditProfileAPIView(APIView):
    permission_classes = [IsAuthenticated]
    model = CustomUser
    serializer_class = EditProfileSerializer

    def get(self, request):
        model_obj = get_object_or_404(self.model, id=request.user.id)
        serializer = self.serializer_class(model_obj, context={'request': request})
        print(serializer.data)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def put(self, request):
        user = request.user.id
        model_obj = get_object_or_404(self.model, id=user)
        serializer = self.serializer_class(model_obj, data=request.data, partial=True, context={'request': request})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response({'message': 'updated successfully'}, status=status.HTTP_200_OK)