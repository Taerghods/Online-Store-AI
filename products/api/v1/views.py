from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from .serializer import *
from products.models import *


class CategoryModelViewSet(viewsets.ModelViewSet):
    model = Category
    queryset = model.objects.all()
    serializer_class = CategorySerializer


class ProductModelViewSet(viewsets.ModelViewSet):
    model = Product
    queryset = model.objects.all()
    serializer_class = ProductSerializer


class DiscountModelViewSet(viewsets.ModelViewSet):
    model = Discount
    queryset = model.objects.all()
    serializer_class = DiscountSerializer