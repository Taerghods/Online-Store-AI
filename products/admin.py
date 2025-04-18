from django.utils.translation import gettext_lazy as _
from django.contrib import admin
from .forms import DiscountAdminForm
from .models import *


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'parent', 'slug', 'is_sub_category', 'get_product_count')
    prepopulated_fields = {'slug': ('name',)}
    search_fields = ('name',)
    list_filter = ('is_sub_category',)

    def get_product_count(self, obj):
        return obj.product_set.count()
    get_product_count.short_description = _('تعداد محصولات')


class ImageInline(admin.TabularInline):
    model = Image
    extra = 1
    def get_max_num(self, request, obj=None, **kwargs):
        if obj and obj.image_set.count() >= 5:
            return 0
        return 5


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ('name', 'brand', 'stock', 'stock_remaining', 'price', 'category',
                   'get_discount', 'created_at', 'updated_at', 'is_deleted')
    search_fields = ('name', 'brand', 'category__name')
    list_filter = ('category', 'created_at', 'is_deleted')
    inlines = [ImageInline]

    def get_discount(self, obj):
        discount = obj.discount
        if discount and discount.is_valid():
            return f"{discount.discount}%"
        return "-"
    get_discount.short_description = _('تخفیف')


@admin.register(Discount)
class DiscountAdmin(admin.ModelAdmin):
    form = DiscountAdminForm
    list_display = ('product', 'discount', 'expires_at', 'is_valid', 'created_at', 'updated_at', 'is_deleted')
    list_filter = ('created_at', 'expires_at', 'is_deleted')
    search_fields = ('product__name',)