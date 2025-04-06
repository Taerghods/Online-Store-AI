from django.contrib import admin
from .forms import DiscountAdminForm
from .models import *


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'parent', 'slug', 'is_sub_category', 'created_at', 'updated_at', 'is_deleted')
    list_filter = ('created_at',)
    ordering = ('-created_at',)
    prepopulated_fields = {'slug': ('name',)}



@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ('name', 'brand', 'stock', 'stock_remaining', 'price', 'created_at', 'updated_at', 'is_deleted', 'category')
    list_filter = ('created_at',)
    search_fields = ('name', 'brand')
    ordering = ('-created_at',)


@admin.register(Discount)
class DiscountAdmin(admin.ModelAdmin):
    form = DiscountAdminForm
    list_display = ('discount', 'expires_at', 'created_at', 'updated_at', 'is_deleted', 'product')
    list_filter = ('created_at',)