from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from django.utils.translation import gettext_lazy as _
from orders.api.v1.serializer import *
from products.models import Product, Discount
from rest_framework.exceptions import ValidationError
from decimal import Decimal
import json


COOKIE_MAX_AGE = 30 * 24 * 60 * 60  # 30 روز


class CartView(APIView):
    permission_classes = [AllowAny]
    serializer_class = CartSerializer

    def post(self, request):
        user = request.user if request.user.is_authenticated else None
        serializer = self.serializer_class(data=request.data, context={'request': request})
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        product = serializer.validated_data['product']
        quantity = serializer.validated_data['quantity']
        product_id = serializer.validated_data['product_id']

        if user:
            cart_item, created = Cart.objects.get_or_create(
                user=user, product=product, defaults={'quantity': 0}
            )
            cart_item.quantity += quantity
            if cart_item.quantity <= 0:
                cart_item.delete()
            else:
                cart_item.save()
            cart_items = Cart.objects.filter(user=user).select_related('product')
            return Response({
                'item': {
                    'product_id': product_id,
                    'quantity': cart_item.quantity if cart_item.quantity > 0 else 0,
                    'product': {'name': product.name, 'price': product.price}
                },
                'total': sum(item.total_price for item in cart_items),
                'items_count': cart_items.count()
            })
        else:
            cart_cookie = request.COOKIES.get('cart', '[]')
            try:
                cart_items = json.loads(cart_cookie)
                if len(cart_items) > 50:
                    return Response({'error': _('سبد خرید بیش از حد بزرگ است.')}, status=status.HTTP_400_BAD_REQUEST)
                for item in cart_items:
                    if item['product_id'] == product_id:
                        item['quantity'] += quantity
                        if item['quantity'] <= 0:
                            cart_items.remove(item)
                        break
                else:
                    if quantity > 0:
                        cart_items.append({'product_id': product_id, 'quantity': quantity})

                product_ids = [item['product_id'] for item in cart_items]
                products = Product.objects.filter(id__in=product_ids).prefetch_related('discount')
                product_map = {p.id: p for p in products}
                total = Decimal('0')
                valid_cart_items = []
                for item in cart_items:
                    product = product_map.get(item['product_id'])
                    if product:
                        try:
                            discount_obj = Discount.objects.filter(product=product, is_active=True).latest('created_at')
                            discount_percent = Decimal(str(discount_obj.discount)) if discount_obj.is_valid() else Decimal('0')
                        except Discount.DoesNotExist:
                            discount_percent = Decimal('0')
                        discount_factor = Decimal('1') - discount_percent / Decimal('100')
                        price = product.price * discount_factor
                        total += price * Decimal(str(item['quantity']))
                        valid_cart_items.append(item)
                    else:
                        continue  # آیتم‌های نامعتبر نادیده گرفته می‌شوند

                response = Response({
                    'item': {
                        'product_id': product_id,
                        'quantity': sum(item['quantity'] for item in valid_cart_items if item['product_id'] == product_id),
                        'product': {'name': product.name, 'price': product.price} if product else {}
                    },
                    'total': total,
                    'items_count': len(valid_cart_items),
                    'items': valid_cart_items
                })
                response.set_cookie('cart', json.dumps(valid_cart_items), max_age=COOKIE_MAX_AGE, httponly=True, samesite='Lax')
                return response
            except json.JSONDecodeError:
                return Response({'error': _('سبد خرید نامعتبر است.')}, status=status.HTTP_400_BAD_REQUEST)

    def get(self, request, product_id=None):
        user = request.user if request.user.is_authenticated else None
        if user:
            if product_id:
                try:
                    cart_item = Cart.objects.get(user=user, product_id=product_id)
                    serializer = self.serializer_class(cart_item, context={'request': request})
                    return Response({
                        'item': serializer.data,
                        'total': cart_item.total_price,
                        'items_count': 1
                    })
                except Cart.DoesNotExist:
                    return Response({'error': _('آیتم سبد خرید یافت نشد.')}, status=status.HTTP_404_NOT_FOUND)
            else:
                cart_items = Cart.objects.filter(user=user).select_related('product')
                total = sum(item.total_price for item in cart_items)
                return Response({
                    'items': self.serializer_class(cart_items, many=True, context={'request': request}).data,
                    'total': total,
                    'items_count': cart_items.count()
                })
        else:
            cart_cookie = request.COOKIES.get('cart', '[]')
            try:
                cart_items = json.loads(cart_cookie)
                product_ids = [item['product_id'] for item in cart_items]
                products = Product.objects.filter(id__in=product_ids).prefetch_related('discount')
                product_map = {p.id: p for p in products}
                total = Decimal('0')
                valid_cart_items = []
                items = []
                if product_id:
                    cart_items = [item for item in cart_items if item['product_id'] == int(product_id)]
                    if not cart_items:
                        return Response({'error': _('آیتم سبد خرید یافت نشد.')}, status=status.HTTP_404_NOT_FOUND)
                for item in cart_items:
                    product = product_map.get(item['product_id'])
                    if product:
                        try:
                            discount_obj = Discount.objects.filter(product=product, is_active=True).latest('created_at')
                            discount_percent = Decimal(str(discount_obj.discount)) if discount_obj.is_valid() else Decimal('0')
                        except Discount.DoesNotExist:
                            discount_percent = Decimal('0')
                        discount_factor = Decimal('1') - discount_percent / Decimal('100')
                        price = product.price * discount_factor
                        item_data = {
                            'product_id': item['product_id'],
                            'quantity': item['quantity'],
                            'product': {
                                'name': product.name,
                                'price': product.price,
                                'product_images': [img.product_image.url for img in product.image_set.all()]
                            },
                            'total_price': price * Decimal(str(item['quantity']))
                        }
                        items.append(item_data)
                        total += price * Decimal(str(item['quantity']))
                        valid_cart_items.append(item)
                response = Response({
                    'items': items,
                    'total': total,
                    'items_count': len(valid_cart_items)
                })
                response.set_cookie('cart', json.dumps(valid_cart_items), max_age=COOKIE_MAX_AGE, httponly=True, samesite='Lax')
                return response
            except json.JSONDecodeError:
                return Response({'error': _('سبد خرید نامعتبر است.')}, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, product_id=None):
        user = request.user if request.user.is_authenticated else None
        if user:
            try:
                cart_item = Cart.objects.get(user=user, product_id=product_id)
                cart_item.delete()
                cart_items = Cart.objects.filter(user=user).select_related('product')
                return Response({
                    'item': {'product_id': product_id, 'quantity': 0},
                    'total': sum(item.total_price for item in cart_items),
                    'items_count': cart_items.count()
                }, status=status.HTTP_200_OK)
            except Cart.DoesNotExist:
                return Response({'error': _('آیتم سبد خرید یافت نشد.')}, status=status.HTTP_404_NOT_FOUND)
        else:
            cart_cookie = request.COOKIES.get('cart', '[]')
            try:
                cart_items = json.loads(cart_cookie)
                valid_cart_items = [item for item in cart_items if item['product_id'] != product_id]
                product_ids = [item['product_id'] for item in valid_cart_items]
                products = Product.objects.filter(id__in=product_ids).prefetch_related('discount')
                product_map = {p.id: p for p in products}
                total = Decimal('0')
                for item in valid_cart_items:
                    product = product_map.get(item['product_id'])
                    if product:
                        try:
                            discount_obj = Discount.objects.filter(product=product, is_active=True).latest('created_at')
                            discount_percent = Decimal(str(discount_obj.discount)) if discount_obj.is_valid() else Decimal('0')
                        except Discount.DoesNotExist:
                            discount_percent = Decimal('0')
                        discount_factor = Decimal('1') - discount_percent / Decimal('100')
                        price = product.price * discount_factor
                        total += price * Decimal(str(item['quantity']))
                response = Response({
                    'item': {'product_id': product_id, 'quantity': 0},
                    'total': total,
                    'items_count': len(valid_cart_items)
                }, status=status.HTTP_200_OK)
                response.set_cookie('cart', json.dumps(valid_cart_items), max_age=COOKIE_MAX_AGE, httponly=True, samesite='Lax')
                return response
            except json.JSONDecodeError:
                return Response({'error': _('سبد خرید نامعتبر است.')}, status=status.HTTP_400_BAD_REQUEST)


class CheckoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = OrderSerializer(data=request.data, context={'request': request})
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        user = request.user
        discount_code = serializer.validated_data.get('discount_code')
        cart_items_data = serializer.validated_data['cart_items']
        snapping_province = serializer.validated_data.get('snapping_province')
        snapping_city = serializer.validated_data.get('snapping_city')
        snapping_street = serializer.validated_data.get('snapping_street')
        snapping_zip_code = serializer.validated_data.get('snapping_zip_code')

        # جمع‌آوری آیتم‌های سبد خرید
        merged_items = {}
        # آیتم‌های ارسالی از کلاینت
        for item in cart_items_data:
            product_id = item['product_id']
            quantity = item['quantity']
            merged_items[product_id] = merged_items.get(product_id, {'quantity': 0, 'product_id': product_id})
            merged_items[product_id]['quantity'] += quantity

        # آیتم‌های دائمی از دیتابیس
        for cart_item in Cart.objects.filter(user=user).select_related('product'):
            product_id = cart_item.product.id
            merged_items[product_id] = merged_items.get(product_id, {'quantity': 0, 'product_id': product_id})
            merged_items[product_id]['quantity'] += cart_item.quantity

        # آیتم‌های موقت از کوکی
        cart_cookie = request.COOKIES.get('cart', '[]')
        try:
            temp_cart = json.loads(cart_cookie)
            temp_serializer = CartSerializer(data=temp_cart, many=True, context={'request': request})
            if temp_serializer.is_valid():
                for item in temp_serializer.validated_data:
                    product = item['product']
                    product_id = product.id
                    quantity = item['quantity']
                    merged_items[product_id] = merged_items.get(product_id, {'quantity': 0, 'product_id': product_id})
                    merged_items[product_id]['quantity'] += quantity
                    # به‌روزرسانی سبد خرید دائمی
                    cart_item, created = Cart.objects.get_or_create(
                        user=user, product=product, defaults={'quantity': quantity}
                    )
                    if not created:
                        cart_item.quantity += quantity
                        cart_item.save()
            else:
                return Response(temp_serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        except json.JSONDecodeError:
            return Response({'error': _('سبد خرید نامعتبر است.')}, status=status.HTTP_400_BAD_REQUEST)

        if not merged_items:
            return Response({'error': _('سبد خرید خالی است.')}, status=status.HTTP_400_BAD_REQUEST)

        # بررسی و به‌روزرسانی موجودی محصولات
        product_ids = [item['product_id'] for item in merged_items.values()]
        products = Product.objects.filter(id__in=product_ids).select_for_update()
        product_map = {p.id: p for p in products}
        for item in merged_items.values():
            product = product_map.get(item['product_id'])
            if not product or item['quantity'] > product.stock_remaining:
                raise ValidationError(
                    f"موجودی محصول {product.name if product else item['product_id']} کافی نیست."
                )
            product.stock_remaining -= item['quantity']
        Product.objects.bulk_update(products, ['stock_remaining'])

        # ایجاد سفارش
        order = Order.objects.create(
            user=user,
            snapping_province=snapping_province,
            snapping_city=snapping_city,
            snapping_street=snapping_street,
            snapping_zip_code=snapping_zip_code
        )

        # ایجاد آیتم‌های سفارش
        order_items = [
            OrderItem(
                order=order,
                product=product_map[item['product_id']],
                quantity=item['quantity']
            )
            for item in merged_items.values()
        ]
        OrderItem.objects.bulk_create(order_items)

        # ایجاد رسید
        receipt = Receipt.objects.create(order=order, discount_code=discount_code)

        # پاک کردن سبد خرید
        Cart.objects.filter(user=user).delete()
        response = Response({
            'order': OrderSerializer(order, context={'request': request}).data,
            'receipt': ReceiptSerializer(receipt).data
        }, status=status.HTTP_201_CREATED)
        response.set_cookie('cart', '[]', max_age=COOKIE_MAX_AGE, httponly=True, samesite='Lax')
        return response