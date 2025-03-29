from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.contrib.sessions.models import Session
from orders.models import *
from .serializers import CartSerializer, CartItemSerializer, OrderSerializer
from products.models import *
from customers.models import CustomUser


class AddToCartView(APIView):
    def post(self, request):
        product_id = request.data.get('product_id')
        quantity = request.data.get('quantity', 1)

        # اگر کاربر لاگین نکرده، از سشن استفاده کن
        if not request.user.is_authenticated:
            if not request.session.session_key:
                request.session.create()
            cart, _ = Cart.objects.get_or_create(session_key=request.session.session_key)
        else:
            cart, _ = Cart.objects.get_or_create(user=request.user)

        product = Product.objects.get(id=product_id, is_deleted=False)
        cart_item, created = Order_item.objects.get_or_create(cart=cart, product=product)
        if not created:
            cart_item.quantity += int(quantity)
            cart_item.save()

        serializer = CartSerializer(cart)
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class CartView(APIView):
    def get(self, request):
        if not request.user.is_authenticated:
            if not request.session.session_key:
                return Response({"items": []})
            cart = Cart.objects.filter(session_key=request.session.session_key).first()
        else:
            cart = Cart.objects.filter(user=request.user).first()

        if not cart:
            return Response({"items": []})
        serializer = CartSerializer(cart)
        return Response(serializer.data)


class CheckoutView(APIView):
    def post(self, request):
        if not request.user.is_authenticated:
            return Response({"error": "Login required"}, status=status.HTTP_401_UNAUTHORIZED)

        cart = Cart.objects.filter(user=request.user).first()
        if not cart or not cart.items.exists():
            return Response({"error": "Cart is empty"}, status=status.HTTP_400_BAD_REQUEST)

        address_id = request.data.get('address_id')
        coupon_code = request.data.get('coupon_code')

        total_price = sum(item.product.price * item.quantity for item in cart.items.all())
        coupon = None
        if coupon_code:
            coupon = Coupon.objects.filter(code=coupon_code, is_deleted=False).first()
            if coupon:
                total_price -= coupon.discount_amount

        order = Order.objects.create(
            user=request.user,
            address_id=address_id,
            total_price=max(total_price, 0),
            coupon=coupon,
            status='pending'
        )
        cart.delete()  # حذف سبد خرید بعد از سفارش
        serializer = OrderSerializer(order)
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class MergeCartView(APIView):
    def post(self, request):
        if not request.user.is_authenticated or not request.session.session_key:
            return Response({"message": "Nothing to merge"}, status=status.HTTP_200_OK)

        session_cart = Cart.objects.filter(session_key=request.session.session_key).first()
        if session_cart:
            user_cart, _ = Cart.objects.get_or_create(user=request.user)
            for item in session_cart.items.all():
                user_item, created = Order_item.objects.get_or_create(cart=user_cart, product=item.product)
                if not created:
                    user_item.quantity += item.quantity
                    user_item.save()
            session_cart.delete()

        serializer = CartSerializer(user_cart)
        return Response(serializer.data, status=status.HTTP_200_OK)