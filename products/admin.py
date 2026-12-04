from django.utils.translation import gettext_lazy as _
from core.admin import *
from .forms import DiscountAdminForm
from .models import *


@admin.register(Category)
class CategoryAdmin(ManagerOnlyAdmin):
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

    def has_view_permission(self, request, obj=None):
        if not request.user.is_authenticated:
            return False
        if request.user.is_superuser or getattr(request.user, 'role', None) == CustomUser.Roles.SUPERVISOR:
            return True
        return getattr(request.user, 'role', None) == CustomUser.Roles.MANAGER

    def has_add_permission(self, request, obj=None):
        if not request.user.is_authenticated:
            return False
        if request.user.is_superuser:
            return True
        return getattr(request.user, 'role', None) == CustomUser.Roles.MANAGER

    def has_change_permission(self, request, obj=None):
        if not request.user.is_authenticated:
            return False
        if request.user.is_superuser:
            return True
        return getattr(request.user, 'role', None) == CustomUser.Roles.MANAGER

    def has_delete_permission(self, request, obj=None):
        if not request.user.is_authenticated:
            return False
        if request.user.is_superuser:
            return True
        return getattr(request.user, 'role', None) == CustomUser.Roles.MANAGER


@admin.register(Product)
class ProductAdmin(ManagerOnlyAdmin):
    readonly_fields = ("stock_remaining",)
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
class DiscountAdmin(ManagerOnlyAdmin):
    form = DiscountAdminForm
    list_display = ('product', 'discount', 'expires_at', 'is_valid', 'created_at', 'updated_at', 'is_deleted')
    list_filter = ('created_at', 'expires_at', 'is_deleted')
    search_fields = ('product__name',)