from django.utils.translation import gettext_lazy as _
from django.utils.html import format_html
from core.admin import *
from .forms import DiscountCodeAdminForm
from .models import *
from .tasks import send_discount_code_notifications_task



@admin.register(DiscountCode)
class DiscountCodeAdmin(ManagerOnlyAdmin):
    form = DiscountCodeAdminForm
    list_display = (
        'code', 'discount', 'max_discount', 'min_order_amount',
        'max_uses', 'max_uses_per_user', 'usage_count',
        'expires_at', 'is_valid', 'is_active', 'is_deleted',
    )
    list_filter = ('created_at', 'expires_at', 'is_active', 'is_deleted')
    search_fields = ('code',)
    readonly_fields = ('created_at', 'updated_at')
    filter_horizontal = ('assigned_users',)
    actions = ('send_discount_codes_to_customers',)

    @admin.action(description='ارسال کد تخفیف به مشتریان انتخاب‌شده')
    def send_discount_codes_to_customers(self, request, queryset):
        queued = 0
        skipped = 0

        for discount_code in queryset:
            if not discount_code.assigned_users.exists():
                skipped += 1
                continue

            try:
                send_discount_code_notifications_task.delay(discount_code.pk)
                queued += 1
            except Exception:
                self.message_user(
                    request,
                    f'ارسال کد {discount_code.code} در صف قرار نگرفت.',
                    level='ERROR',
                )

        self.message_user(
            request,
            f'{queued} کد برای ارسال در صف قرار گرفت؛ '
            f'{skipped} کد عمومی یا بدون مشتری انتخاب‌شده نادیده گرفته شد.',
        )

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
    list_display = ('order', 'product', 'quantity', 'unit_price', 'discounted_price', 'created_at')
    search_fields = ('order.user.username', 'product.name', 'quantity', 'unit_price', 'discounted_price',)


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


@admin.register(ReturnRequest)
class ReturnRequestAdmin(OperatorOnlyAdmin):
    list_display = (
        "id", "order", "reason", "status",
        "reviewed_by", "received_by", "created_at",
    )
    list_filter = ("status", "created_at", "reviewed_at", "received_at")
    search_fields = (
        "order__id", "order__user__username",
        "reason", "customer_note",
    )
    readonly_fields = (
        "order", "reason", "customer_note", "status",
        "decision_note", "reviewed_by", "reviewed_at",
        "received_by", "received_at", "created_at", "updated_at",
    )
    ordering = ("-created_at",)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(ReturnRequestItem)
class ReturnRequestItemAdmin(OperatorOnlyAdmin):
    list_display = (
        "return_request", "order_item",
        "requested_quantity", "accepted_quantity", "restocked_at",
    )
    list_filter = ("restocked_at", "created_at")
    search_fields = (
        "return_request__id",
        "return_request__order__id",
        "order_item__product__name",
    )
    readonly_fields = (
        "return_request", "order_item",
        "requested_quantity", "accepted_quantity",
        "restocked_at", "created_at", "updated_at",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Refund)
class RefundAdmin(OperatorOnlyAdmin):
    list_display = (
        "id", "return_request", "payment",
        "amount_toman", "method", "status",
        "reference", "processed_by", "processed_at",
    )
    list_filter = ("status", "method", "created_at", "processed_at")
    search_fields = (
        "reference",
        "return_request__order__id",
        "return_request__order__user__username",
    )
    readonly_fields = (
        "return_request", "payment", "amount_toman", "amount_rial",
        "method", "status", "reference", "note",
        "processed_by", "processed_at", "created_at", "updated_at",
    )
    ordering = ("-created_at",)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(InventoryTransaction)
class InventoryTransactionAdmin(OperatorOnlyAdmin):
    list_display = (
        "id", "product", "order", "transaction_type",
        "quantity_delta", "balance_after", "reference", "created_at",
    )
    list_filter = ("transaction_type", "created_at")
    search_fields = ("product__name", "order__id", "reference")
    readonly_fields = (
        "product", "order", "quantity_delta", "balance_after",
        "transaction_type", "reference", "idempotency_key", "created_at",
    )
    ordering = ("-created_at", "-id")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(OutboxEvent)
class OutboxEventAdmin(OperatorOnlyAdmin):
    list_display = (
        "event_id", "event_type", "aggregate_id", "status",
        "attempts", "available_at", "published_at",
    )
    list_filter = ("status", "event_type", "created_at")
    search_fields = ("aggregate_id", "event_type")
    readonly_fields = (
        "event_id", "event_type", "aggregate_type", "aggregate_id",
        "payload", "status", "attempts", "available_at", "locked_at",
        "published_at", "last_error", "created_at",
    )
    ordering = ("-created_at", "-id")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False




@admin.register(OutboxDelivery)
class OutboxDeliveryAdmin(ManagerOnlyAdmin):
    list_display = ("event", "channel", "status", "attempts", "available_at", "sent_at")
    list_filter = ("channel", "status", "created_at")
    search_fields = ("event__event_id", "event__aggregate_id", "last_error")
    readonly_fields = tuple(field.name for field in OutboxDelivery._meta.fields)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
