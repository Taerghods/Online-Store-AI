from django.utils.translation import gettext_lazy as _
from django.contrib import admin
from .forms import DiscountCodeAdminForm
from .models import *



@admin.register(DiscountCode)
class DiscountCodeAdmin(admin.ModelAdmin):
    form = DiscountCodeAdminForm
    list_display = ('code', 'discount', 'max_discount', 'expires_at', 'is_valid', 'created_at', 'updated_at', 'is_deleted')
    list_filter = ('created_at', 'expires_at', 'is_active', 'is_deleted')
    search_fields = ('code',)
    readonly_fields = ('created_at', 'updated_at')

    def is_valid(self, obj):
        return obj.is_valid()
    is_valid.boolean = True
    is_valid.short_description = _('معتبر')

@admin.register(CartItem)
class CartItemAdmin(admin.ModelAdmin):
    list_display = ('user', 'product', 'quantity')
    search_fields = ('user.username', 'product.name', 'quantity',)


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ('user', 'address', 'status_buy', 'status_payment', 'created_at')
    list_filter = ('created_at',)
    search_fields = ('user.username', 'receipt.created_at', 'status_buy', 'status_payment', 'created_at')
    ordering = ('-created_at',)


@admin.register(OrderItem)
class OrderItemAdmin(admin.ModelAdmin):
    list_display = ('order', 'product', 'quantity', 'price_with_discount', 'created_at')
    search_fields = ('order.user.username', 'product.name', 'quantity', 'price_with_discount',)


@admin.register(Receipt)
class ReceiptAdmin(admin.ModelAdmin):
    list_display = ('total_price', 'final_price', 'created_at', 'updated_at', 'is_deleted', 'discount_code', 'order')
    list_filter = ('created_at',)
    search_fields = ('final_price', 'created_at',)
    ordering = ('-created_at',)