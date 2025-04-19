from rest_framework import viewsets
from core.permissions import *
from .serializer import *
from orders.models import *


class DiscountCodeModelViewSet(viewsets.ModelViewSet):
    model = DiscountCode
    queryset = model.objects.all()
    serializer_class = DiscountCodeSerializer


class OrderModelViewSet(viewsets.ModelViewSet):
    model = Order
    queryset = model.objects.all()
    serializer_class = OrderSerializer


class OrderItemModelViewSet(viewsets.ModelViewSet):
    model = OrderItem
    queryset = model.objects.all()
    serializer_class = OrderItemSerializer


class ReceiptModelViewSet(viewsets.ModelViewSet):
    model = Receipt
    queryset = model.objects.all()
    serializer_class = ReceiptSerializer