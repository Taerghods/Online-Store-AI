from rest_framework.generics import get_object_or_404
from rest_framework.permissions import AllowAny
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


class ProductByCategoryAPIView(APIView):
    permission_classes = []  # AllowAny هم می‌تونی بزاری اگه احراز هویت نمی‌خوای

    def get_subcategories(self, category):
        subcategories = Category.objects.filter(parent=category)
        ids = [category.id]
        for sub in subcategories:
            ids += self.get_subcategories(sub)
        return ids

    def get(self, request, *args, **kwargs):
        category_id = request.GET.get('category')
        if not category_id:
            return Response({"error": "پارامتر category الزامی است."}, status=status.HTTP_400_BAD_REQUEST)

        try:
            category = Category.objects.get(id=category_id)
        except Category.DoesNotExist:
            return Response({"error": "دسته‌بندی پیدا نشد."}, status=status.HTTP_404_NOT_FOUND)

        all_category_ids = self.get_subcategories(category)
        products = Product.objects.filter(category_id__in=all_category_ids)
        serializer = ProductShowSerializer(products, many=True, context={'request': request})
        return Response({"results": serializer.data}, status=status.HTTP_200_OK)


class CategoryShowAPIView(APIView):
    permission_classes = [AllowAny]
    model = Category
    serializer_class = CategorySerializer

    def get(self, request, pk=None, *args, **kwargs):
        if pk is None:
            model_list = self.model.objects.all()
            serializer = self.serializer_class(model_list, many=True, context={'request': request})
            return Response(serializer.data, status=status.HTTP_200_OK)

        model_obj = get_object_or_404(self.model, id=pk)
        serializer = self.serializer_class(model_obj)
        return Response(serializer.data, status=status.HTTP_200_OK)


class ProductShowAPIView(APIView):
    permission_classes = [AllowAny]
    model = Product
    serializer_class = ProductShowSerializer

    def get(self, request, pk=None, *args, **kwargs):
        category_id = request.GET.get('category')  # 👈 گرفتن category از URL

        if pk is None:
            queryset = self.model.objects.all()
            if category_id:
                queryset = queryset.filter(category_id=category_id)  # 👈 فیلتر بر اساس دسته‌بندی
            serializer = self.serializer_class(queryset, many=True, context={'request': request})
            return Response(serializer.data, status=status.HTTP_200_OK)

        model_obj = get_object_or_404(self.model, id=pk)
        serializer = self.serializer_class(model_obj)
        return Response(serializer.data, status=status.HTTP_200_OK)



# class ProductListView(APIView):
#     def get(self, request):
#         # نمایش همه محصولات
#         products = Product.objects.all()
#         product_serializer = ProductSerializer(products, many=True, context={'request': request})
#
#         # نمایش دسته‌بندی‌ها
#         categories = Category.objects.all()
#         category_serializer = CategorySerializer(categories, many=True, context={'request': request})
#
#         return Response({"products": product_serializer.data, "categories": category_serializer.data}, status=status.HTTP_200_OK)
#
#
# class CategoryProductListView(APIView):
#     def get(self, request, slug):
#         # دریافت دسته‌بندی خاص بر اساس slug
#         category = Category.objects.filter(slug=slug).first()
#         if not category:
#             return Response({"error": "Category not found"}, status=status.HTTP_404_NOT_FOUND)
#
#         # دریافت محصولات مرتبط با این دسته‌بندی
#         products = Product.objects.filter(category=category)
#         product_serializer = ProductSerializer(products, many=True)
#
#         return Response(product_serializer.data, status=status.HTTP_200_OK)


# class CategoryViewSet(viewsets.ModelViewSet):
#     permission_classes = [AllowAny]
#     queryset = Category.objects.filter(is_deleted=False)
#     serializer_class = CategorySerializer
#
#     def get_queryset(self):
#         return Category.objects.filter(parent=None, is_deleted=False)
#
#     @action(detail=True, methods=['get'], permission_classes=[AllowAny])
#     def subcategories(self, request, pk=None):
#         category = self.get_object()
#         subcategories = category.category_set.filter(is_deleted=False)
#         serializer = self.get_serializer(subcategories, many=True)
#         return Response(serializer.data)
#
#
# class ProductViewSet(viewsets.ModelViewSet):
#     permission_classes = [AllowAny]
#     queryset = Product.objects.filter(is_deleted=False)
#     serializer_class = ProductSerializer
#
#     def get_queryset(self):
#         category_slug = self.request.query_params.get('category', None)
#         if category_slug == 'all':
#             return Product.objects.filter(is_deleted=False)
#         elif category_slug:
#             category = get_object_or_404(Category, slug=category_slug, is_deleted=False)
#             return Product.objects.filter(category=category, is_deleted=False)
#         return Product.objects.filter(is_deleted=False)
#
#     @action(detail=True, methods=['get'], permission_classes=[AllowAny])
#     def images(self, request, pk=None):
#         product = self.get_object()
#         images = product.image_set.all()
#         return Response([img.product_image.url for img in images])