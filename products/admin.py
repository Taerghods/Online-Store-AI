from django.contrib import admin
from .forms import DiscountAdminForm
from .models import *


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'parent', 'slug', 'is_sub_category', 'created_at', 'updated_at', 'is_deleted')
    list_filter = ('created_at',)
    ordering = ('-created_at',)
    prepopulated_fields = {'slug': ('name',)}


class ImageInline(admin.TabularInline):
    model = Image
    extra = 1
    def get_max_num(self, request, obj=None, **kwargs):
        if obj and obj.image_set.count() >= 5:
            return 0
        return 5

@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ('name', 'brand', 'stock', 'stock_remaining', 'price', 'created_at', 'updated_at', 'is_deleted', 'category')
    list_filter = ('created_at',)
    search_fields = ('name', 'brand')
    ordering = ('-created_at',)
    inlines = [ImageInline]


@admin.register(Discount)
class DiscountAdmin(admin.ModelAdmin):
    form = DiscountAdminForm
    list_display = ('discount', 'expires_at', 'created_at', 'updated_at', 'is_deleted', 'product')
    list_filter = ('created_at',)