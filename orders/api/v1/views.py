from pip._vendor.requests.models import Response
from rest_framework.views import APIView
from django.contrib.sessions.models import Session
from orders.models import *


class AddToCartView(APIView):
    def post(self, request):
        product_id = request.data.get('product_id')
        quantity = request.data.get('quantity', 1)
        if not request.user.is_authenticated:
            cart, _ = Cart.objects.get_or_create(session_key=request.session.session_key)
        else:
            cart, _ = Cart.objects.get_or_create(user=request.user)
        # اضافه کردن آیتم به سبد
        return Response({"message": "Item added"})