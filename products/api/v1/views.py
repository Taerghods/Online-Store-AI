from pip._vendor.requests.models import Response
from rest_framework import viewsets, filters, status
from rest_framework.generics import get_object_or_404
from rest_framework.permissions import AllowAny
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.views import APIView
from rest_framework_word_filter.filter import FullWordSearchFilter
from .serializer import *
from products.models import *


class CategoryModelViewSet(viewsets.ModelViewSet):
    model = Category
    queryset = model.objects.all()
    serializer_class = CategorySerializer
    permission_classes = [AllowAny]


class ProductModelViewSet(viewsets.ModelViewSet):
    model = Product
    queryset = model.objects.all()
    serializer_class = ProductSerializer
    permission_classes = [AllowAny]


class DiscountModelViewSet(viewsets.ModelViewSet):
    model = Discount
    queryset = model.objects.all()
    serializer_class = DiscountSerializer


# --------------------------------------------------


# class ProductDetailAPIView(APIView):
#     model = Product
#     serializer_class = ProductSerializer
#     permission_classes = [AllowAny]
#
#     def get(self, request):
#         model_obj = get_object_or_404(self.model)
#         serializer = self.serializer_class(model_obj, context={'request': request})
#         return Response(serializer.data, status=status.HTTP_200_OK)


class ProductByCategoryViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = ProductSerializer
    permission_classes = [AllowAny]

    filter_backends = [DjangoFilterBackend, filters.SearchFilter, FullWordSearchFilter]
    search_fields = ['name', 'brand']
    filterset_fields = ['category']
    word_fields = ['name', 'brand']

    def get_queryset(self):
        """
        فیلتر کردن محصولات بر اساس category_id از URL
        """
        category_id = self.kwargs.get('category_id')
        if category_id:
            try:
                category = Category.objects.get(id=category_id)
                category_ids = category.get_all_subcategories().values_list('id', flat=True)
                return Product.objects.filter(category__id__in=category_ids, is_deleted=False).select_related(
                    'category').prefetch_related('comment_set', 'discount')
            except Category.DoesNotExist:
                return Product.objects.none()
        return Product.objects.filter(is_deleted=False).select_related('category').prefetch_related('comment_set', 'discount')
