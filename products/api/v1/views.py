from rest_framework.generics import get_object_or_404
from rest_framework.response import Response
from rest_framework import viewsets, status
from rest_framework.views import APIView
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


# --------------------------------------------------


class CategoryProductsAPIView(APIView):
    # serializer_class = CategoryProductsSerializer


    def get(self, request):
        category_id = request.query_params.get('category_id')

        if category_id:
            # اگر category_id ارسال شده، محصولات آن دسته‌بندی را برگردان
            try:
                category = get_object_or_404(Category, id=category_id)
                products = Product.objects.filter(category=category, is_deleted=False)
                serializer = CategoryWithProductsSerializer(category, context={'request': request})
                if not products.exists():
                    return Response(
                        {"detail": "No products found in this category.", "category": CategorySerializer(category, context={'request': request}).data},
                        status=status.HTTP_200_OK
                    )
                return Response(serializer.data, status=status.HTTP_200_OK)
            except ValueError:
                return Response(
                    {"detail": "Invalid category_id provided."},
                    status=status.HTTP_400_BAD_REQUEST
                )
        else:
            # اگر category_id ارسال نشده، لیست تمام دسته‌بندی‌ها را برگردان
            categories = Category.objects.all()
            serializer = CategorySerializer(categories, many=True, context={'request': request})
            return Response(serializer.data, status=status.HTTP_200_OK)