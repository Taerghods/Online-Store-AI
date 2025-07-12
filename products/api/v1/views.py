from rest_framework import viewsets, filters, generics
from rest_framework.permissions import AllowAny
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.views import APIView
from rest_framework_word_filter.filter import FullWordSearchFilter
from rest_framework.decorators import action
from rest_framework.response import Response
from .serializer import *
from products.models import *


class ProductModelViewSet(viewsets.ModelViewSet):
    model = Product
    queryset = Product.objects.all()
    serializer_class = ProductSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        category_id = self.request.query_params.get('category')
        if category_id:
            return Product.objects.filter(category_id=category_id)
        return Product.objects.all()


class CategoryModelViewSet(viewsets.ModelViewSet):
    model = Category
    queryset = model.objects.all()
    serializer_class = CategorySerializer
    permission_classes = [AllowAny]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, FullWordSearchFilter]
    search_fields = ['name']  # اضافه کردن امکان جستجو بر اساس نام

    def get_queryset(self):
        parent_id = self.request.query_params.get('parent')
        search_query = self.request.query_params.get('search', None)

        if search_query:
            return Category.objects.filter(name__icontains=search_query)

        if parent_id:
            return Category.objects.filter(parent_id=parent_id)
        return Category.objects.filter(parent__isnull=True)


class DiscountModelViewSet(viewsets.ModelViewSet):
    model = Discount
    queryset = model.objects.all()
    serializer_class = DiscountSerializer


# --------------------------------------------------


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


class ProductCountView(APIView):
    def get(self, request):
        count = Product.objects.count()
        return Response({'count': count})
