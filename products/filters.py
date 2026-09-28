import django_filters
from .models import Product, Category


class ProductFilter(django_filters.FilterSet):
    search = django_filters.CharFilter(method="filter_search")
    category = django_filters.NumberFilter(field_name="category_id")

    def filter_search(self, queryset, name, value):
        return queryset.filter(name__icontains=value) | queryset.filter(brand__icontains=value)

    class Meta:
        model = Product
        fields = ["category", "search"]


class CategoryFilter(django_filters.FilterSet):
    search = django_filters.CharFilter(field_name="name", lookup_expr="icontains")
    parent = django_filters.NumberFilter(field_name="parent_id")

    class Meta:
        model = Category
        fields = ["search", "parent"]