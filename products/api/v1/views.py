from rest_framework.response import Response
from rest_framework import viewsets, status
from rest_framework.views import APIView
from core.permissions import *
from .serializer import *
from products.models import *


class CategoryModelViewSet(viewsets.ModelViewSet):
    permission_classes = [IsProductManager]
    model = Category
    queryset = model.objects.all()
    serializer_class = CategorySerializer


class ProductModelViewSet(viewsets.ModelViewSet):
    permission_classes = [IsProductManager]
    model = Product
    queryset = model.objects.all()
    serializer_class = ProductSerializer
    permission_classes = [IsProductManager]


class DiscountModelViewSet(viewsets.ModelViewSet):
    permission_classes = [IsProductManager]
    model = Discount
    queryset = model.objects.all()
    serializer_class = DiscountSerializer
    permission_classes = [permissions.IsAdminUser | IsProductManager | ReadOnlyForSupervisor]


class ProductListView(APIView):
    def get(self, request):
        # نمایش همه محصولات
        products = Product.objects.all()
        product_serializer = ProductSerializer(products, many=True)

        # نمایش دسته‌بندی‌ها
        categories = Category.objects.all()
        category_serializer = CategorySerializer(categories, many=True)

        return Response({"products": product_serializer.data, "categories": category_serializer.data}, status=status.HTTP_200_OK)


class CategoryProductListView(APIView):
    def get(self, request, slug):
        # دریافت دسته‌بندی خاص بر اساس slug
        category = Category.objects.filter(slug=slug).first()
        if not category:
            return Response({"error": "Category not found"}, status=status.HTTP_404_NOT_FOUND)

        # دریافت محصولات مرتبط با این دسته‌بندی
        products = Product.objects.filter(category=category)
        product_serializer = ProductSerializer(products, many=True)

        return Response(product_serializer.data, status=status.HTTP_200_OK)
