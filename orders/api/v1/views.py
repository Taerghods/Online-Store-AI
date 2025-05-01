from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from django.utils.translation import gettext_lazy as _
from django.db import transaction
from orders.models import Cart
from orders.api.v1.serializer import *
from products.models import Product
import json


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
            with transaction.atomic():
                cart_item, created = Cart.objects.get_or_create(
                    user=user, product=product, defaults={'quantity': 0}
                )
                cart_item.quantity += quantity
                if cart_item.quantity <= 0:
                    cart_item.delete()
                else:
                    cart_item.save()
                serializer = self.serializer_class(cart_item, context={'request': request}) if cart_item.quantity > 0 else None
                return Response({
                    'item': {
                        'product_id': product_id,
                        'quantity': cart_item.quantity if cart_item.quantity > 0 else 0,
                        'product': {'name': product.name, 'price': product.price}
                    },
                    'total': sum(item.total_price for item in Cart.objects.filter(user=user)),
                    'items_count': Cart.objects.filter(user=user).count()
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
                products = Product.objects.filter(id__in=product_ids)
                product_map = {p.id: p for p in products}
                total = 0
                for item in cart_items:
                    product = product_map.get(item['product_id'])
                    if product:
                        price = product.price
                        total += price * item['quantity']

                response = Response({
                    'item': {
                        'product_id': product_id,
                        'quantity': sum(item['quantity'] for item in cart_items if item['product_id'] == product_id),
                        'product': {'name': product.name, 'price': product.price} if product else {}
                    },
                    'total': total,
                    'items_count': len(cart_items),
                    'items': cart_items
                })
                response.set_cookie('cart', json.dumps(cart_items), max_age=30*24*60*60, httponly=True, samesite='Lax')
                return response
            except json.JSONDecodeError:
                return Response({'error': _('سبد خرید نامعتبر است.')}, status=status.HTTP_400_BAD_REQUEST)

    def get(self, request):
        user = request.user if request.user.is_authenticated else None
        if user:
            cart_items = Cart.objects.filter(user=user)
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
                products = Product.objects.filter(id__in=product_ids)
                product_map = {p.id: p for p in products}
                total = 0
                items = []
                for item in cart_items:
                    product = product_map.get(item['product_id'])
                    if product:
                        items.append({
                            'product_id': item['product_id'],
                            'quantity': item['quantity'],
                            'product': {
                                'name': product.name,
                                'price': product.price,
                                'product_images': [product.image.url] if product.image else []
                            },
                            'total_price': product.price * item['quantity']
                        })
                        total += product.price * item['quantity']
                return Response({
                    'items': items,
                    'total': total,
                    'items_count': len(cart_items)
                })
            except json.JSONDecodeError:
                return Response({'error': _('سبد خرید نامعتبر است.')}, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, product_id=None):
        user = request.user if request.user.is_authenticated else None
        if user:
            try:
                with transaction.atomic():
                    cart_item = Cart.objects.get(user=user, product_id=product_id)
                    cart_item.delete()
                return Response({
                    'item': {'product_id': product_id, 'quantity': 0},
                    'total': sum(item.total_price for item in Cart.objects.filter(user=user)),
                    'items_count': Cart.objects.filter(user=user).count()
                }, status=status.HTTP_200_OK)
            except Cart.DoesNotExist:
                return Response({'error': _('آیتم سبد خرید یافت نشد.')}, status=status.HTTP_404_NOT_FOUND)
        else:
            cart_cookie = request.COOKIES.get('cart', '[]')
            try:
                cart_items = json.loads(cart_cookie)
                cart_items = [item for item in cart_items if item['product_id'] != product_id]
                product_ids = [item['product_id'] for item in cart_items]
                products = Product.objects.filter(id__in=product_ids)
                product_map = {p.id: p for p in products}
                total = 0
                for item in cart_items:
                    product = product_map.get(item['product_id'])
                    if product:
                        total += product.price * item['quantity']
                response = Response({
                    'item': {'product_id': product_id, 'quantity': 0},
                    'total': total,
                    'items_count': len(cart_items)
                }, status=status.HTTP_200_OK)
                response.set_cookie('cart', json.dumps(cart_items), max_age=30*24*60*60, httponly=True, samesite='Lax')
                return response
            except json.JSONDecodeError:
                return Response({'error': _('سبد خرید نامعتبر است.')}, status=status.HTTP_400_BAD_REQUEST)


class CheckoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = OrderSerializer(data=request.data, context={'request': request})
        if serializer.is_valid():
            with transaction.atomic():
                user = request.user
                address_id = serializer.validated_data.get('address_id')
                new_address_data = serializer.validated_data.get('new_address')
                discount_code = serializer.validated_data.get('discount_code')
                cart_items_data = serializer.validated_data['cart_items']

                # مدیریت آدرس
                if address_id:
                    address = address_id
                elif new_address_data:
                    address_serializer = AddressSerializer(data=new_address_data, context={'request': request})
                    if address_serializer.is_valid():
                        address = address_serializer.save(user=user)
                    else:
                        return Response(address_serializer.errors, status=status.HTTP_400_BAD_REQUEST)
                else:
                    return Response(
                        {'error': _('آدرس نامعتبر است.')},
                        status=status.HTTP_400_BAD_REQUEST
                    )

                # جمع‌آوری آیتم‌های سبد خرید
                cart_items = []
                # آیتم‌های دائمی از دیتابیس
                for cart_item in Cart.objects.filter(user=user).select_related('product'):
                    cart_items.append({
                        'product_id': cart_item.product.id,
                        'quantity': cart_item.quantity
                    })

                # آیتم‌های موقت از کوکی
                cart_cookie = request.COOKIES.get('cart', '[]')
                try:
                    temp_cart = json.loads(cart_cookie)
                    temp_serializer = CartSerializer(data=temp_cart, many=True, context={'request': request})
                    if temp_serializer.is_valid():
                        for item in temp_serializer.validated_data:
                            product = item['product']
                            quantity = item['quantity']
                            cart_item, created = Cart.objects.get_or_create(
                                user=user, product=product, defaults={'quantity': quantity}
                            )
                            if not created:
                                cart_item.quantity += quantity
                                cart_item.save()
                            cart_items.append({
                                'product_id': product.id,
                                'quantity': quantity
                            })
                except json.JSONDecodeError:
                    pass

                # آیتم‌های ارسالی از کلاینت
                cart_items.extend([
                    {'product_id': item['product_id'], 'quantity': item['quantity']}
                    for item in cart_items_data
                ])

                if not cart_items:
                    return Response(
                        {'error': _('سبد خرید خالی است.')},
                        status=status.HTTP_400_BAD_REQUEST
                    )

                # ادغام آیتم‌ها
                merged_items = {}
                for item in cart_items:
                    product_id = item['product_id']
                    quantity = item['quantity']
                    if product_id in merged_items:
                        merged_items[product_id]['quantity'] += quantity
                    else:
                        merged_items[product_id] = {'product_id': product_id, 'quantity': quantity}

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
                order = Order.objects.create(user=user, address=address)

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
                receipt = Receipt.objects.create(
                    order=order,
                    discount_code=discount_code
                )

                # پاک کردن سبد خرید
                Cart.objects.filter(user=user).delete()
                response = Response({
                    'order': OrderSerializer(order, context={'request': request}).data,
                    'receipt': ReceiptSerializer(receipt).data
                }, status=status.HTTP_201_CREATED)
                response.set_cookie('cart', '[]', max_age=30*24*60*60, httponly=True, samesite='Lax')
                return response
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)