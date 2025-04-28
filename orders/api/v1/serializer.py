from rest_framework import serializers
from accounts.api.v1.serializer import AddressSerializer
from orders.models import *
from django.utils import timezone
from products.api.v1.serializer import ProductSerializer


class DiscountCodeSerializer(serializers.ModelSerializer):
    expires_in = serializers.SerializerMethodField()
    receipt = serializers.CharField(source='receipt_set.id', read_only=True)
    discount = serializers.SerializerMethodField()

    class Meta:
        model = DiscountCode
        fields = ['id', 'receipt', 'code', 'discount', 'expires_at', 'expires_in']

    def get_discount(self, obj):
        return f"{obj.discount}%" if obj.discount is not None else None

    def get_expires_in(self, obj):
        try:
            expires_at = obj.expires_at
            if not expires_at:
                return None

            now = timezone.now()
            delta = expires_at - now

            if delta.total_seconds() <= 0:
                return "منقضی شده"

            days = delta.days
            hours = delta.seconds // 3600

            if days > 0:
                return f"{days} روز مانده"
            elif hours > 0:
                return f"{hours} ساعت مانده"
            else:
                minutes = (delta.seconds % 3600) // 60
                return f"{minutes} دقیقه مانده"
        except Discount.DoesNotExist:
            return None


class CartSerializer(serializers.ModelSerializer):
    product = ProductSerializer(read_only=True)
    product_id = serializers.PrimaryKeyRelatedField(queryset=Product.objects.all(), source='product', write_only=True)
    total = serializers.SerializerMethodField()
    items_count = serializers.SerializerMethodField()

    class Meta:
        model = Cart
        fields = ['id', 'user', 'total', 'items_count''product', 'product_id', 'quantity', 'total_price']
        read_only_fields = ['id', 'user', 'items', 'total', 'items_count''product', 'total_price']

    def get_total(self, obj):
        if obj.user:
            return sum(item.total_price for item in Cart.objects.filter(user=obj.user))
        return sum(item.total_price for item in Cart.objects.filter(cart_id=obj.cart_id))

    def get_items_count(self, obj):
        if obj.user:
            return Cart.objects.filter(user=obj.user).count()
        return Cart.objects.filter(cart_id=obj.cart_id).count()


class OrderSerializer(serializers.ModelSerializer):
    username = serializers.ReadOnlyField(source='user.username')
    address = AddressSerializer(read_only=True)
    address_id = serializers.PrimaryKeyRelatedField(queryset=Address.objects.all(), source='address', write_only=True, required=True)

    class Meta:
        model = Order
        fields = ['id', 'user', 'username', 'status_buy', 'status_payment', 'created_at']


class OrderItemSerializer(serializers.ModelSerializer):
    product_name = serializers.ReadOnlyField(source='product.name')
    price = serializers.ReadOnlyField(source='product.price')
    discount = serializers.SerializerMethodField()

    class Meta:
        model = OrderItem
        fields = ['id', 'order', 'product_name', 'price', 'quantity', 'discount', 'discounted_price', 'created_at']

    def get_discount(self, obj):
        try:
            discount_value = obj.product.discount.discount
            return f"{discount_value}%" if discount_value is not None else None
        except Discount.DoesNotExist:
            return None


class ReceiptSerializer(serializers.ModelSerializer):
    product_name = serializers.ReadOnlyField(source='product.name')
    discount_code = serializers.SerializerMethodField()

    class Meta:
        model = Receipt
        fields = ['id', 'order', 'product_name', 'discount_code', 'total_price', 'final_price', 'created_at']
        read_only_fields = ['id', 'total_price', 'final_price', 'created_at']

    def get_discount_code(self, obj):
        try:
            discount_value = obj.discount_code.discount  # دسترسی به تخفیف کد تخفیف
            return f"{discount_value}%" if discount_value is not None else None
        except Discount.DoesNotExist:
            return None
