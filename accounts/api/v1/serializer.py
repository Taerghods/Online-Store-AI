from django.contrib.auth import authenticate
from accounts.models import *
from rest_framework import serializers
from django.utils.translation import gettext_lazy as _
from rest_framework_simplejwt.tokens import RefreshToken
from ...otp_redis import *


class SignUpSerializer(serializers.ModelSerializer):
    confirm_password = serializers.CharField(write_only=True, max_length=255, label='confirm')

    class Meta:
        model = CustomUser
        fields = ['username', 'email', 'password', 'confirm_password']
        extra_kwargs = {'password': {'write_only': True}}

    def validate(self, data):
        if data.get('password') != data.get('confirm_password'):
            raise serializers.ValidationError({"confirm_password": "The password and its repetition do not match. Please check again."})
        return data

    def create(self, validated_data):
        validated_data.pop('confirm_password')
        return CustomUser.objects.create_user(**validated_data)

    def to_representation(self, instance):
        return {
            "email": instance.email,
            "username": instance.username
        }

    def validate_email(self, value):
        if CustomUser.objects.filter(email=value).exists():
            raise serializers.ValidationError("این ایمیل قبلاً ثبت شده.")
        return value

    def validate_username(self, value):
        if CustomUser.objects.filter(username=value).exists():
            raise serializers.ValidationError("این نام کاربری قبلاً استفاده شده.")
        return value


class SignInPassSerializer(serializers.Serializer):
    username = serializers.CharField(required=True, label="username")
    password = serializers.CharField(required=True, write_only=True, label="password")

    def get_token(self, user):
        token = RefreshToken.for_user(user)
        token['username'] = user.username
        return {
            'access': str(token.access_token),
            'refresh': str(token),
            'role': user.role
        }

    def validate(self, data):
        username = data.get("username")
        password = data.get("password")

        if not username or not password:
            raise serializers.ValidationError({"detail": "نام کاربری و رمز عبور الزامی هستند."})

        user = authenticate(username=username, password=password)
        if not user:
            raise serializers.ValidationError(
                {"detail": "نام کاربری یا رمز عبور اشتباه است. لطفاً دوباره امتحان کنید."})
        if not user.is_active:
            raise serializers.ValidationError({"detail": "حساب کاربری شما غیرفعال است."})

        return {
            "user": user,
            "token": self.get_token(user)
        }


class SendOtpSerializer(serializers.Serializer):
    email = serializers.EmailField(required=True, label="email")

    def validate_email(self, data):
        user = CustomUser.objects.filter(email__iexact=data).first()
        if not user:
            raise serializers.ValidationError("کاربری با این ایمیل یافت نشد.")
        if not user.is_active:
            raise serializers.ValidationError("حساب کاربری غیرفعال است.")
        return data


class SignInOtpSerializer(serializers.Serializer):
    email = serializers.EmailField(required=True, label="email")
    otp = serializers.CharField(required=True, label="otp")

    def get_token(self, user):
        token = RefreshToken.for_user(user)
        token['username'] = user.username
        return {
            'access': str(token.access_token),
            'refresh': str(token),
            'role': user.role
        }

    def validate(self, data):
        email = data.get("email")
        otp = data.get("otp")

        try:
            user = CustomUser.objects.get(email__iexact=email)  #Case-insensitive
            if not user.is_active:
                raise serializers.ValidationError({"detail": "حساب کاربری غیرفعال است."})
            if not verify_otp(email, otp):
                raise serializers.ValidationError({"detail": "کد OTP نامعتبر یا منقضی شده است."})
            return {
                "user": user,
                "token": self.get_token(user)
            }

        except CustomUser.DoesNotExist:
            raise serializers.ValidationError({"detail": "کاربری با این ایمیل یافت نشد."})


class SignOutSerializer(serializers.ModelSerializer):
    class Meta:
        model = CustomUser
        fields = ('id', 'email')


# ====================================


class CustomUserSerializer(serializers.ModelSerializer):
    address = serializers.SerializerMethodField()

    class Meta:
        model = CustomUser
        fields = ['id', 'username', 'tell', 'email', 'password', 'role', 'address']

    extra_kwargs = {
        'password': {'write_only': True},
    }

    def get_address(self, obj):
        addresses = obj.addresses.all()
        return [{
            'id': address.id,
            'province': address.province,
            'city': address.city,
            'street': address.street,
            'zip_code': address.zip_code
        } for address in addresses]

    def validate_tell(self, data):
        if data == "":
            data = None
        if data:
            qs = CustomUser.objects.filter(tell=data)
            if self.instance:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise serializers.ValidationError("این شماره قبلاً ثبت شده.")
        return data


class ProfileSerializer(serializers.ModelSerializer):

    class Meta:
        model = CustomUser
        fields = ['username', 'tell', 'email', 'password']

    extra_kwargs = {
        'password': {'write_only': True, 'required': False},
        'username': {'read_only': True},
        'email': {'required': False}
    }



    def validate_tell(self, data):
        if data == "":
            data = None
        if data:
            qs = CustomUser.objects.filter(tell=data)
            if self.instance:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise serializers.ValidationError("این شماره قبلاً ثبت شده.")
        return data

    def validate_email(self, value):
        if value:
            qs = CustomUser.objects.filter(email=value)
            if self.instance:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise serializers.ValidationError("این ایمیل قبلاً ثبت شده.")
        return value

    def update(self, instance, validated_data):
        password = validated_data.pop('password', None)
        password_changed = False

        # به‌روزرسانی فیلدها
        for attr, value in validated_data.items():
            setattr(instance, attr, value)

        # اگر رمز عبور تغییر کرده باشد
        if password:
            instance.set_password(password)
            password_changed = True

        instance.save()

        # برای اطلاع ویو که پسورد تغییر کرده
        instance._password_changed = password_changed
        return instance


class AddressSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source='user.username', read_only=True)

    class Meta:
        model = Address
        # fields = '__all__'
        fields = ['id', 'user', 'username', 'province', 'city', 'street', 'zip_code', 'latitude', 'longitude']
        extra_kwargs = {
            'user': {'read_only': True}
        }

    def create(self, validated_data):
        # اضافه کردن کاربر جاری به داده‌های معتبر
        validated_data['user'] = self.context['request'].user
        return super().create(validated_data)

    def validate(self, data):
        latitude = data.get(
            'latitude', getattr(self.instance, 'latitude', None)
        )
        longitude = data.get(
            'longitude', getattr(self.instance, 'longitude', None)
        )
        if (latitude is None) != (longitude is None):
            raise serializers.ValidationError(
                "برای ثبت موقعیت، عرض و طول جغرافیایی باید همزمان ارسال شوند."
            )

        user = self.context.get('request').user  # گرفتن کاربر از request

        # اگر ID آدرس وجود نداشت (آدرس جدید است)، چک می‌کنیم
        if not self.instance:
            existing_address = Address.objects.filter(
                user=user,
                province__iexact=data['province'],
                city__iexact=data['city'],
                street__iexact=data['street'],
                zip_code=data['zip_code']
            ).exists()
            if existing_address:
                raise serializers.ValidationError("You have already added this address.")

        return data

    def validate_zip_code(self, value):
        if not value.isdigit():
            raise serializers.ValidationError(_("کد پستی باید عددی باشد."))
        return value