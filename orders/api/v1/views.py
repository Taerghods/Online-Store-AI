from pip._vendor.requests.models import Response
from rest_framework import viewsets , status
from rest_framework.decorators import action
from rest_framework.generics import get_object_or_404
from rest_framework.permissions import *
from .serializer import *
from orders.models import *
from uuid import uuid4
from django.core.exceptions import ValidationError
from django.db import transaction


class CartModelViewSet(viewsets.ModelViewSet):
    queryset = Cart.objects.all()
    serializer_class = CartSerializer
    permission_classes = [AllowAny]  # اجازه دسترسی بدون لاگین

    def get_queryset(self):
        cart_id = self.request.query_params.get('cart_id')
        if self.request.user.is_authenticated:
            return Cart.objects.filter(user=self.request.user)
        elif cart_id:
            return Cart.objects.filter(cart_id=cart_id)
        return Cart.objects.none()

    def create(self, request, *args, **kwargs):
        cart_id = request.data.get('cart_id')
        product_id = request.data.get('product_id')
        quantity = int(request.data.get('quantity', 1))

        # بررسی موجودی محصول
        try:
            product = Product.objects.get(id=product_id)
            if quantity > product.stock_remaining:
                return Response(
                    {"error": f"موجودی محصول کافی نیست. موجودی: {product.stock_remaining}"},
                    status=status.HTTP_400_BAD_REQUEST
                )
        except Product.DoesNotExist:
            return Response({"error": "محصول یافت نشد"}, status=status.HTTP_404_NOT_FOUND)

        # اگر کاربر لاگین کرده است
        if request.user.is_authenticated:
            cart, created = Cart.objects.get_or_create(
                user=request.user,
                product=product,
                defaults={'quantity': quantity}
            )
            if not created:
                cart.quantity += quantity
                try:
                    cart.full_clean()
                    cart.save()
                except ValidationError as e:
                    return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
        else:
            # برای کاربران غیرلاگین
            if not cart_id:
                cart_id = str(uuid.uuid4())
            cart, created = Cart.objects.get_or_create(
                cart_id=cart_id,
                product=product,
                defaults={'quantity': quantity}
            )
            if not created:
                cart.quantity += quantity
                try:
                    cart.full_clean()
                    cart.save()
                except ValidationError as e:
                    return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

        serializer = self.get_serializer(cart)
        return Response({"cart_id": cart.cart_id, **serializer.data}, status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        quantity = int(request.data.get('quantity', instance.quantity))

        if quantity < 1:
            return Response({"error": "تعداد نمی‌تواند کمتر از ۱ باشد"}, status=status.HTTP_400_BAD_REQUEST)
        if quantity > instance.product.stock_remaining:
            return Response(
                {"error": f"موجودی محصول کافی نیست. موجودی: {instance.product.stock_remaining}"},
                status=status.HTTP_400_BAD_REQUEST
            )

        instance.quantity = quantity
        instance.save()
        serializer = self.get_serializer(instance)
        return Response(serializer.data)

    @action(detail=False, methods=['get'])
    def summary(self, request):
        cart_id = request.query_params.get('cart_id')
        if request.user.is_authenticated:
            carts = Cart.objects.filter(user=request.user)
        elif cart_id:
            carts = Cart.objects.filter(cart_id=cart_id)
        else:
            return Response({"error": "cart_id یا لاگین مورد نیاز است"}, status=status.HTTP_400_BAD_REQUEST)

        serializer = self.get_serializer(carts, many=True)
        total = sum(cart.total_price for cart in carts)
        items_count = carts.count()
        return Response({
            "items": serializer.data,
            "total": total,
            "items_count": items_count
        })


class OrderModelViewSet(viewsets.ModelViewSet):
    queryset = Order.objects.all()
    serializer_class = OrderSerializer
    permission_classes = [IsAuthenticated]  # فقط کاربران لاگین‌شده

    def get_queryset(self):
        return Order.objects.filter(user=self.request.user)

    @action(detail=False, methods=['post'], url_path='create-from-cart')
    def create_from_cart(self, request):
        cart_id = request.data.get('cart_id')
        address_id = request.data.get('address_id')

        # بررسی آدرس
        try:
            address = Address.objects.get(id=address_id, user=request.user)
        except Address.DoesNotExist:
            return Response({"error": "آدرس یافت نشد"}, status=status.HTTP_404_NOT_FOUND)

            # دریافت سبد خرید با قفل دیتابیس
            with transaction.atomic():
                carts = Cart.objects.select_for_update().filter(cart_id=cart_id) if cart_id else Cart.objects.select_for_update().filter(user=request.user)
                if not carts.exists():
                    return Response({"error": "سبد خرید خالی است"}, status=status.HTTP_400_BAD_REQUEST)

        # ایجاد سفارش و آیتم‌های آن به‌صورت اتمی
        try:
            with transaction.atomic():
                # ایجاد سفارش
                order = Order.objects.create(
                    user=request.user,
                    address=address,
                    status_buy='pending',
                    status_payment='Not_Paid'
                )

                # انتقال آیتم‌های سبد خرید به OrderItem
                for cart in carts:
                    OrderItem.objects.create(
                        order=order,
                        product=cart.product,
                        quantity=cart.quantity,
                        price_with_discount=cart.total_price
                    )

                # ایجاد فاکتور
                receipt = Receipt.objects.create(
                    order=order,
                    discount_code=None,  # در صورت نیاز می‌توانید کد تخفیف را اینجا اضافه کنید
                    total_price=sum(cart.total_price for cart in carts)
                )

                # پاک کردن سبد خرید
                carts.delete()

            # سریالایز کردن پاسخ
            order_serializer = OrderSerializer(order)
            receipt_serializer = ReceiptSerializer(receipt)
            return Response({
                "order": order_serializer.data,
                "receipt": receipt_serializer.data
            }, status=status.HTTP_201_CREATED)

        except ValidationError as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


# class DiscountCodeModelViewSet(viewsets.ModelViewSet):
#     model = DiscountCode
#     queryset = model.objects.all()
#     serializer_class = DiscountCodeSerializer
#
#
# class CartModelViewSet(viewsets.ModelViewSet):
#     queryset = Cart.objects.all()
#     serializer_class = CartSerializer
#     permission_classes = [AllowAny]  # اجازه به همه برای سبد خرید
#
#     def get_cart_id(self, request):
#         """گرفتن یا ایجاد cart_id از کوکی"""
#         cart_id = request.COOKIES.get('cart_id')
#         if not cart_id:
#             cart_id = str(uuid4())
#         return cart_id
#
#     def get_queryset(self):
#         """گرفتن سبد خرید بر اساس cart_id یا کاربر"""
#         if self.request.user.is_authenticated:
#             return Cart.objects.filter(user=self.request.user)
#         cart_id = self.get_cart_id(self.request)
#         return Cart.objects.filter(cart_id=cart_id)
#
#     def perform_create(self, serializer):
#         """ایجاد آیتم سبد خرید"""
#         if self.request.user.is_authenticated:
#             serializer.save(user=self.request.user)
#         else:
#             cart_id = self.get_cart_id(self.request)
#             serializer.save(cart_id=cart_id)
#
#     def create(self, request, *args, **kwargs):
#         """ایجاد یا به‌روزرسانی آیتم سبد خرید"""
#         product_id = request.data.get('product_id')
#         quantity = int(request.data.get('quantity', 1))
#
#         try:
#             if self.request.user.is_authenticated:
#                 cart_item, created = Cart.objects.get_or_create(
#                     user=self.request.user,
#                     product_id=product_id,
#                     defaults={'quantity': quantity}
#                 )
#             else:
#                 cart_id = self.get_cart_id(self.request)
#                 cart_item, created = Cart.objects.get_or_create(
#                     cart_id=cart_id,
#                     product_id=product_id,
#                     defaults={'quantity': quantity}
#                 )
#
#             if not created:
#                 cart_item.quantity += quantity
#                 cart_item.save()
#
#             serializer = self.get_serializer(cart_item)
#             response = Response(serializer.data, status=status.HTTP_201_CREATED)
#             if not self.request.COOKIES.get('cart_id'):
#                 response.set_cookie('cart_id', cart_id)
#             return response
#         except ValidationError as e:
#             return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)
#
#     @action(detail=False, methods=['post'], permission_classes=[IsAuthenticated])
#     def checkout(self, request):
#         """انتقال سبد خرید به سفارش"""
#         try:
#             with transaction.atomic():
#                 # گرفتن سبد خرید کاربر
#                 cart_items = Cart.objects.filter(user=request.user)
#                 # resized_image = Image.open(io.BytesIO(image_data)).resize((512, 512))
#                 if not cart_items.exists():
#                     return Response({'error': 'سبد خرید خالی است'}, status=status.HTTP_400_BAD_REQUEST)
#
#                 # ایجاد سفارش
#                 address_id = request.data.get('address_id')
#                 order = Order.objects.create(
#                     user=request.user,
#                     address_id=address_id,
#                     status_buy='pending',
#                     status_payment='Not_Paid'
#                 )
#
#                 # انتقال آیتم‌ها به OrderItem
#                 for cart_item in cart_items:
#                     OrderItem.objects.create(
#                         order=order,
#                         product=cart_item.product,
#                         quantity=cart_item.quantity,
#                         price_with_discount=cart_item.product.price * cart_item.quantity
#                     )
#
#                 # ایجاد فاکتور
#                 receipt = Receipt.objects.create(
#                     order=order,
#                     discount_code=request.data.get('discount_code', None),
#                 )
#
#                 # پاک کردن سبد خرید
#                 cart_items.delete()
#
#                 return Response({
#                     'order': OrderSerializer(order).data,
#                     'receipt': ReceiptSerializer(receipt).data
#                 }, status=status.HTTP_201_CREATED)
#         except ValidationError as e:
#             return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)
#
#     @action(detail=False, methods=['get'], permission_classes=[IsAuthenticated])
#     def merge_cart(self, request):
#         """ادغام سبد خرید مهمان با سبد خرید کاربر پس از لاگین"""
#         cart_id = self.get_cart_id(request)
#         guest_cart_items = Cart.objects.filter(cart_id=cart_id)
#
#         if not guest_cart_items.exists():
#             return Response({'message': 'هیچ سبد خرید مهمانی وجود ندارد'}, status=status.HTTP_200_OK)
#
#         try:
#             with transaction.atomic():
#                 for guest_item in guest_cart_items:
#                     user_cart_item, created = Cart.objects.get_or_create(
#                         user=request.user,
#                         product=guest_item.product,
#                         defaults={'quantity': guest_item.quantity}
#                     )
#                     if not created:
#                         user_cart_item.quantity += guest_item.quantity
#                         user_cart_item.save()
#                 guest_cart_items.delete()
#
#             return Response({'message': 'سبد خرید ادغام شد'}, status=status.HTTP_200_OK)
#         except ValidationError as e:
#             return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)
#
#
# class OrderModelViewSet(viewsets.ModelViewSet):
#     queryset = Order.objects.all()
#     serializer_class = OrderSerializer
#     permission_classes = [IsAuthenticated]
#
#     def get_queryset(self):
#         """فقط سفارشات کاربر لاگین شده"""
#         return Order.objects.filter(user=self.request.user)
#
#
# class OrderItemModelViewSet(viewsets.ModelViewSet):
#     queryset = OrderItem.objects.all()
#     serializer_class = OrderItemSerializer
#     permission_classes = [IsAuthenticated]
#
#     def get_queryset(self):
#         """فقط آیتم‌های سفارشات کاربر لاگین شده"""
#         return OrderItem.objects.filter(order__user=self.request.user)
#
#
# class ReceiptModelViewSet(viewsets.ModelViewSet):
#     queryset = Receipt.objects.all()
#     serializer_class = ReceiptSerializer
#     permission_classes = [IsAuthenticated]
#
#     def get_queryset(self):
#         """فقط فاکتورهای کاربر لاگین شده"""
#         return Receipt.objects.filter(order__user=self.request.user)




#
#
# class CartModelViewSet(viewsets.ModelViewSet):
#     serializer_class = CartSerializer
#
#     def get_queryset(self):
#         return Cart.objects.filter(user=self.request.user)
#
#     def get_object(self):
#         return self.request.user.cart
#
#     @action(detail=False, methods=['get'])
#     def my_cart(self, request):
#         cart, created = Cart.objects.get_or_create(user=request.user)
#         serializer = self.get_serializer(cart)
#         return Response(serializer.data)
#
#     def perform_create(self, serializer):
#         cart = get_object_or_404(Cart, user=self.request.user)
#         product = serializer.validated_data['product']
#         quantity = serializer.validated_data.get('quantity', 1)
#
#         cart_item, created = Cart.objects.get_or_create(
#             cart=cart,
#             product=product,
#             defaults={'quantity': quantity}
#         )
#
#         if not created:
#             cart_item.quantity += quantity
#             cart_item.save()
#
#     def perform_update(self, serializer):
#         instance = self.get_object()
#         new_quantity = serializer.validated_data.get('quantity', instance.quantity)
#
#         if new_quantity < 1:
#             instance.delete()
#             return Response(status=status.HTTP_204_NO_CONTENT)
#
#         serializer.save()
#
#
# class OrderModelViewSet(viewsets.ModelViewSet):
#     model = Order
#     serializer_class = OrderSerializer
#     permission_classes = [IsAuthenticated]
#
#
#     def get_queryset(self):
#         return Order.objects.filter(user=self.request.user)
#
#     def perform_create(self, serializer):
#         cart = get_object_or_404(Cart, user=self.request.user)
#         if not cart.items.exists():
#             return Response(
#                 {'detail': 'سبد خرید شما خالی است.'},
#                 status=status.HTTP_400_BAD_REQUEST
#             )
#
#         order = serializer.save(user=self.request.user)
#
#         # تبدیل CartItem به OrderItem
#         for cart_item in cart.items.all():
#             OrderItem.objects.create(
#                 order=order,
#                 product=cart_item.product,
#                 quantity=cart_item.quantity
#             )
#
#         # خالی کردن سبد خرید
#         cart.items.all().delete()
#
#         # ایجاد رسید
#         Receipt.objects.create(order=order)
#
#         return Response(OrderSerializer(order).data, status=status.HTTP_201_CREATED)
#
#
# class OrderItemModelViewSet(viewsets.ModelViewSet):
#     model = OrderItem
#     queryset = model.objects.all()
#     serializer_class = OrderItemSerializer
#
#
# class ReceiptModelViewSet(viewsets.ModelViewSet):
#     model = Receipt
#     serializer_class = ReceiptSerializer
#     permission_classes = [IsAuthenticated]
#
#     def get_queryset(self):
#         return Receipt.objects.filter(order__user=self.request.user)
#
#     @action(detail=True, methods=['patch'])
#     def apply_discount(self, request, pk=None):
#         receipt = self.get_object()
#         discount_code_id = request.data.get('discount_code_id')
#
#         if not discount_code_id:
#             return Response(
#                 {'detail': 'کد تخفیف الزامی است.'},
#                 status=status.HTTP_400_BAD_REQUEST
#             )
#
#         try:
#             receipt.discount_code_id = discount_code_id
#             receipt.save()
#             return Response(self.get_serializer(receipt).data)
#         except Exception as e:
#             return Response(
#                 {'detail': str(e)},
#                 status=status.HTTP_400_BAD_REQUEST
#             )