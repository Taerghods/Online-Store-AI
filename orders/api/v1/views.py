from rest_framework import viewsets
from core.permissions import *
from .serializer import *
from orders.models import *


class DiscountCodeModelViewSet(viewsets.ModelViewSet):
    permission_classes = [permissions.IsAdminUser | IsProductManager | ReadOnlyForSupervisor]
    model = DiscountCode
    queryset = model.objects.all()
    serializer_class = DiscountCodeSerializer


class OrderModelViewSet(viewsets.ModelViewSet):
    permission_classes = [IsOperator]
    model = Order
    queryset = model.objects.all()
    serializer_class = OrderSerializer
    permission_classes = [IsOperator]


class OrderItemModelViewSet(viewsets.ModelViewSet):
    permission_classes = [IsOperator]
    model = OrderItem
    queryset = model.objects.all()
    serializer_class = OrderItemSerializer


class ReceiptModelViewSet(viewsets.ModelViewSet):
    permission_classes = [IsOperator]
    model = Receipt
    queryset = model.objects.all()
    serializer_class = ReceiptSerializer