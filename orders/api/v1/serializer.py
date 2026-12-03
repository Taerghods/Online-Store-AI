import json
from rest_framework import serializers
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from orders.models import *
from products.api.v1.serializer import ProductSerializer
from accounts.api.v1.serializer import AddressSerializer
from products.models import Product
from accounts.models import Address
from decimal import Decimal


class DiscountCodeSerializer(serializers.ModelSerializer):
    expires_in = serializers.SerializerMethodField()
    discount = serializers.SerializerMethodField()
    usage_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = DiscountCode
        fields = [
            'id', 'code', 'discount', 'max_discount',
            'max_uses', 'max_uses_per_user', 'min_order_amount',
            'usage_count', 'expires_at', 'expires_in', 'is_active',
        ]

    def get_discount(self, obj):
        return f"{obj.discount}%" if obj.discount is not None else None

    def get_expires_in(self, obj):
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


class CartSerializer(serializers.ModelSerializer):
    product = ProductSerializer(read_only=True)
    product_id = serializers.IntegerField(write_only=True, required=True)
    quantity = serializers.IntegerField(required=True)
    discount = serializers.SerializerMethodField()
    total = serializers.SerializerMethodField(read_only=True)
    items_count = serializers.SerializerMethodField(read_only=True)
    total_price = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = Cart
        fields = ['id', 'product', 'product_id', 'quantity', 'discount', 'total_price', 'total', 'items_count']
        read_only_fields = ['id', 'product', 'discount', 'total_price', 'total', 'items_count']

    def validate(self, data):
        product_id = data.get('product_id')
        quantity = data.get('quantity')
        if quantity == 0:
            raise serializers.ValidationError(_("تعداد تغییر باید غیرصفر باشد."))
        try:
            product = Product.objects.get(id=product_id)
            if quantity > product.stock_remaining:
                raise serializers.ValidationError(
                    _("موجودی محصول کافی نیست. موجودی: %(stock)s") % {'stock': product.stock_remaining}
                )
            data['product'] = product
        except Product.DoesNotExist:
            raise serializers.ValidationError(_("محصول یافت نشد."))
        return data

    def get_discount(self, obj):
        try:
            discount = Discount.objects.filter(product=obj.product, is_active=True).latest('created_at')
            if discount.is_valid():
                return f"{discount.discount}%"
        except Discount.DoesNotExist:
            pass
        return "0%"

    def get_total(self, obj):
        user = self.context['request'].user if self.context.get('request') and self.context['request'].user.is_authenticated else None
        if user:
            cart_items = Cart.objects.filter(user=user).select_related('product')
            return sum(Decimal(item.total_price) for item in cart_items)
        else:
            cart_cookie = self.context['request'].COOKIES.get('cart', '[]')
            try:
                cart_items = json.loads(cart_cookie)
                if not cart_items:
                    return Decimal('0')
                product_ids = [item['product_id'] for item in cart_items]
                products = Product.objects.filter(id__in=product_ids).prefetch_related('discount')
                product_map = {p.id: p for p in products}
                total = Decimal('0')
                for item in cart_items:
                    product = product_map.get(item['product_id'])
                    if product:
                        try:
                            discount_obj = Discount.objects.filter(product=product, is_active=True).latest('created_at')
                            discount_percent = Decimal(str(discount_obj.discount)) if discount_obj and discount_obj.is_valid() else Decimal('0')
                        except Discount.DoesNotExist:
                            discount_percent = Decimal('0')
                        discount_factor = Decimal('1') - discount_percent / Decimal('100')
                        price = product.price * discount_factor
                        total += price * Decimal(str(item['quantity']))
                return total
            except json.JSONDecodeError:
                return Decimal('0')

    def get_items_count(self, obj):
        user = self.context['request'].user if self.context.get('request') and self.context['request'].user.is_authenticated else None
        if user:
            return Cart.objects.filter(user=user).count()
        else:
            cart_cookie = self.context['request'].COOKIES.get('cart', '[]')
            try:
                cart_items = json.loads(cart_cookie)
                product_ids = [item['product_id'] for item in cart_items]
                valid_products = Product.objects.filter(id__in=product_ids).values_list('id', flat=True)
                return sum(1 for item in cart_items if item['product_id'] in valid_products)
            except json.JSONDecodeError:
                return 0

    def get_total_price(self, obj):
        product = obj.product
        if not product:
            return Decimal('0')
        try:
            discount_obj = Discount.objects.filter(product=product, is_active=True).latest('created_at')
            discount_percent = Decimal(str(discount_obj.discount)) if discount_obj.is_valid() else Decimal('0')
        except Discount.DoesNotExist:
            discount_percent = Decimal('0')
        discount_factor = Decimal('1') - discount_percent / Decimal('100')
        final_price = product.price * discount_factor
        return final_price * obj.quantity


class OrderSerializer(serializers.ModelSerializer):
    username = serializers.ReadOnlyField(source='user.username')
    address = serializers.SerializerMethodField()
    address_id = serializers.PrimaryKeyRelatedField(
        queryset=Address.objects.all(),
        write_only=True,
        required=False,
        allow_null=True
    )
    new_address = AddressSerializer(
        write_only=True,
        required=False,
        allow_null=True
    )
    discount_code = serializers.CharField(
        write_only=True,
        required=False,
        allow_null=True
    )

    class Meta:
        model = Order
        fields = [
            'id', 'user', 'username', 'address',
            'address_id', 'new_address',
            'status_buy', 'status_payment',
            'snapping_province', 'snapping_city',
            'snapping_street', 'snapping_zip_code',
            'created_at', 'discount_code'
        ]
        read_only_fields = [
            'id', 'user', 'username',
            'status_buy', 'status_payment', 'created_at'
        ]

    def get_address(self, obj):
        return {
            'province': obj.snapping_province,
            'city': obj.snapping_city,
            'street': obj.snapping_street,
            'zip_code': obj.snapping_zip_code,
            'latitude': obj.snapping_latitude,
            'longitude': obj.snapping_longitude,
        }

    def validate(self, data):
        user = self.context['request'].user
        address_id = data.get('address_id')
        new_address_data = data.get('new_address')

        if address_id and new_address_data:
            raise serializers.ValidationError(
                _("نمی‌توانید همزمان آدرس موجود و آدرس جدید ارائه دهید.")
            )

        if not address_id and not new_address_data:
            raise serializers.ValidationError(
                _("باید یک آدرس موجود انتخاب کنید یا آدرس جدید ارائه دهید.")
            )

        if address_id and address_id.user_id != user.id:
            raise serializers.ValidationError(
                _("آدرس انتخاب‌شده متعلق به کاربر نیست.")
            )

        return data

    def validate_discount_code(self, value):
        if not value:
            return None

        try:
            discount = DiscountCode.objects.get(code=value)
        except DiscountCode.DoesNotExist:
            raise serializers.ValidationError(_("کد تخفیف وجود ندارد."))

        user = self.context["request"].user
        if not discount.is_valid_for_user(user):
            raise serializers.ValidationError(
                _("کد تخفیف نامعتبر است یا برای شما فعال نیست.")
            )

        return discount

    def create(self, validated_data):
        raise serializers.ValidationError(
            _("ثبت سفارش باید از طریق فرایند Checkout انجام شود.")
        )


class OrderItemSerializer(serializers.ModelSerializer):
    product_name = serializers.ReadOnlyField(source='product.name')
    price = serializers.ReadOnlyField(source='product.price')
    discount = serializers.SerializerMethodField()

    class Meta:
        model = OrderItem
        fields = ['id', 'order', 'product_name', 'price', 'quantity', 'discount', 'discounted_price', 'created_at']
        read_only_fields = ['id', 'order', 'product_name', 'price', 'discount', 'discounted_price', 'created_at']

    def get_discount(self, obj):
        try:
            discount_value = obj.product.discount.discount
            return f"{discount_value}%" if discount_value is not None else None
        except AttributeError:
            return None


class ReceiptSerializer(serializers.ModelSerializer):
    discount_code = serializers.SerializerMethodField()

    class Meta:
        model = Receipt
        fields = ['id', 'order', 'discount_code', 'total_price', 'final_price', 'created_at']
        read_only_fields = ['id', 'order', 'total_price', 'final_price', 'created_at']

    def get_discount_code(self, obj):
        if obj.discount_code and obj.discount_code.is_valid():
            return f"{obj.discount_code.discount}%"
        return None

    def validate(self, data):
        # این فقط برای ایجاد/به‌روزرسانی دستی رسید از طریق API است
        if self.instance:
            if self.instance.total_price == 0:
                raise serializers.ValidationError(_("قیمت کل نمی‌تواند صفر باشد."))
            if self.instance.final_price == 0:
                raise serializers.ValidationError(_("قیمت نهایی نمی‌تواند صفر باشد."))
        return data


class OrderHistoryItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source='product.name', read_only=True)
    line_total = serializers.IntegerField(source='discounted_price', read_only=True)

    class Meta:
        model = OrderItem
        fields = ['id', 'product_name', 'quantity', 'line_total']


class OrderHistoryReceiptSerializer(serializers.ModelSerializer):
    discount_code = serializers.CharField(
        source='discount_code.code', read_only=True, allow_null=True
    )

    class Meta:
        model = Receipt
        fields = ['id', 'total_price', 'final_price', 'discount_code', 'created_at']


class OrderHistoryShipmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Shipment
        fields = [
            "carrier", "tracking_number", "note",
            "shipped_at", "delivered_at",
        ]
        read_only_fields = fields


class OrderHistorySerializer(serializers.ModelSerializer):
    items = OrderHistoryItemSerializer(source='orderitem_set', many=True, read_only=True)
    receipt = OrderHistoryReceiptSerializer(read_only=True)
    address = serializers.SerializerMethodField()
    shipment = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = [
            'id', 'status_buy', 'status_payment', 'created_at',
            'address', 'items', 'receipt', 'shipment',
        ]

    def get_shipment(self, obj):
        shipment = getattr(obj, "shipment", None)
        if shipment is None:
            return None
        return OrderHistoryShipmentSerializer(shipment).data

    def get_address(self, obj):
        return {
            'province': obj.snapping_province,
            'city': obj.snapping_city,
            'street': obj.snapping_street,
            'zip_code': obj.snapping_zip_code,
            'latitude': obj.snapping_latitude,
            'longitude': obj.snapping_longitude,
        }


class RecentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Receipt
        fields = ['id', 'order', 'total_price', 'final_price', 'created_at']
        read_only_fields = fields



class ReturnRequestItemInputSerializer(serializers.Serializer):
    order_item_id = serializers.IntegerField(min_value=1)
    quantity = serializers.IntegerField(min_value=1)


class ReturnRequestCreateSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=100)
    customer_note = serializers.CharField(required=False, allow_blank=True)
    items = ReturnRequestItemInputSerializer(many=True, allow_empty=False)

    def validate_items(self, items):
        item_ids = [item["order_item_id"] for item in items]
        if len(item_ids) != len(set(item_ids)):
            raise serializers.ValidationError(
                _("هر قلم سفارش فقط یک‌بار باید در درخواست ثبت شود.")
            )
        return items


class ReturnRequestItemReadSerializer(serializers.ModelSerializer):
    order_item = serializers.IntegerField(
        source="order_item_id",
        read_only=True,
    )
    product_name = serializers.CharField(
        source="order_item.product.name",
        read_only=True,
    )

    class Meta:
        model = ReturnRequestItem
        fields = [
            "id",
            "order_item",
            "product_name",
            "requested_quantity",
            "accepted_quantity",
            "restocked_at",
        ]
        read_only_fields = fields


class ReturnRequestReadSerializer(serializers.ModelSerializer):
    order_id = serializers.IntegerField(read_only=True)
    items = ReturnRequestItemReadSerializer(many=True, read_only=True)

    class Meta:
        model = ReturnRequest
        fields = [
            "id",
            "order_id",
            "reason",
            "customer_note",
            "status",
            "decision_note",
            "created_at",
            "reviewed_at",
            "received_at",
            "items",
        ]
        read_only_fields = fields
