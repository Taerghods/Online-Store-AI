from django.utils.translation import gettext_lazy as _
from django.utils.html import format_html
from core.admin import *
from .forms import DiscountCodeAdminForm
from .models import *



@admin.register(DiscountCode)
class DiscountCodeAdmin(ManagerOnlyAdmin):
    form = DiscountCodeAdminForm
    list_display = ('code', 'discount', 'max_discount', 'expires_at', 'is_valid', 'created_at', 'updated_at', 'is_deleted')
    list_filter = ('created_at', 'expires_at', 'is_active', 'is_deleted')
    search_fields = ('code',)
    readonly_fields = ('created_at', 'updated_at')

    def is_valid(self, obj):
        return obj.is_valid()
    is_valid.boolean = True
    is_valid.short_description = _('معتبر')


@admin.register(Cart)
class CartAdmin(OperatorOnlyAdmin):
    list_display = ('product', 'user', 'quantity', 'total_price')


@admin.register(Order)
class OrderAdmin(OperatorOnlyAdmin):
    readonly_fields = (
        'status_buy',
        'snapping_latitude',
        'snapping_longitude',
        'destination_map_link',
    )
    list_display = (
        'user', 'status_buy', 'status_payment',
        'destination_map_link', 'created_at',
    )
    list_filter = ('created_at',)
    search_fields = ('user.username', 'receipt.created_at', 'status_buy', 'status_payment', 'created_at')
    ordering = ('-created_at',)

    @admin.display(description='موقعیت مقصد روی نقشه')
    def destination_map_link(self, obj):
        lat = obj.snapping_latitude
        lon = obj.snapping_longitude
        if lat is None or lon is None:
            return 'موقعیت ثبت نشده است'

        url = (
            f'https://www.openstreetmap.org/'
            f'?mlat={lat}&mlon={lon}#map=17/{lat}/{lon}'
        )
        return format_html(
            '<a href="{}" target="_blank" rel="noopener noreferrer">'
            'نمایش مقصد روی نقشه</a>',
            url,
        )


@admin.register(OrderItem)
class OrderItemAdmin(OperatorOnlyAdmin):
    list_display = ('order', 'product', 'quantity', 'discounted_price', 'created_at')
    search_fields = ('order.user.username', 'product.name', 'quantity', 'discounted_price',)


@admin.register(Payment)
class PaymentAdmin(OperatorOnlyAdmin):
    list_display = (
        "id", "order", "amount_toman", "amount_rial",
        "status", "gateway_code", "ref_id", "created_at",
    )
    list_filter = ("status", "created_at")
    search_fields = (
        "authority", "ref_id", "order__user__username",
        "gateway_message",
    )
    readonly_fields = (
        "order", "amount_toman", "amount_rial", "authority",
        "ref_id", "status", "gateway_code", "gateway_message",
        "verification_started_at", "created_at", "updated_at",
    )
    ordering = ("-created_at", "-id")


@admin.register(Receipt)
class ReceiptAdmin(OperatorOnlyAdmin):
    list_display = ('total_price', 'final_price', 'created_at', 'updated_at', 'is_deleted', 'discount_code', 'order')
    list_filter = ('created_at',)
    search_fields = ('final_price', 'created_at',)
    ordering = ('-created_at',)

@admin.register(OrderStatusHistory)
class OrderStatusHistoryAdmin(OperatorOnlyAdmin):
    list_display = ("order", "from_status", "to_status", "changed_by", "changed_at")
    list_filter = ("from_status", "to_status", "changed_at")
    search_fields = ("order__id", "changed_by__username", "note")
    ordering = ("-changed_at",)
    readonly_fields = (
        "order", "from_status", "to_status",
        "changed_by", "changed_at", "note",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Shipment)
class ShipmentAdmin(OperatorOnlyAdmin):
    list_display = (
        "order", "carrier", "tracking_number",
        "shipped_at", "delivered_at",
    )
    list_filter = ("carrier", "shipped_at", "delivered_at")
    search_fields = (
        "tracking_number", "carrier", "order__user__username",
    )
    readonly_fields = ("shipped_at", "delivered_at", "created_at", "updated_at")
    ordering = ("-created_at",)
