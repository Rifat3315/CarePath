from django.contrib import admin, messages

from .models import InsufficientStock, Order, OrderEvent, OrderItem, Payment
from .notifications import order_email


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ["product", "product_name", "unit_price", "quantity"]
    can_delete = False


class OrderEventInline(admin.TabularInline):
    model = OrderEvent
    extra = 0
    readonly_fields = ["from_status", "to_status", "by", "note", "created_at"]
    can_delete = False


class PaymentInline(admin.TabularInline):
    model = Payment
    extra = 0
    readonly_fields = ["method", "tran_id", "amount", "status", "val_id", "created_at"]
    exclude = ["gateway_response"]
    can_delete = False


def _make_action(status, label):
    @admin.action(description=label)
    def action(modeladmin, request, queryset):
        done = 0
        for order in queryset:
            try:
                order.set_status(status, by=request.user, note="Changed in admin")
                order_email(order, f"Order {order.number} is now {order.get_status_display().lower()}")
                done += 1
            except (InsufficientStock, ValueError) as exc:
                modeladmin.message_user(request, f"{order.number}: {exc}", messages.ERROR)
        if done:
            modeladmin.message_user(request, f"{done} order(s) updated.", messages.SUCCESS)

    action.__name__ = f"mark_{status}"
    return action


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ["number", "user", "status", "payment_method", "payment_status", "total", "created_at"]
    list_filter = ["status", "payment_method", "payment_status", "created_at"]
    search_fields = ["number", "user__email", "full_name", "phone"]
    readonly_fields = ["number", "user", "subtotal", "delivery_fee", "total", "status", "created_at", "updated_at"]
    inlines = [OrderItemInline, PaymentInline, OrderEventInline]
    date_hierarchy = "created_at"
    actions = [
        _make_action(Order.Status.CONFIRMED, "Confirm selected orders (reduces stock)"),
        _make_action(Order.Status.SHIPPED, "Mark selected orders as shipped"),
        _make_action(Order.Status.DELIVERED, "Mark selected orders as delivered"),
        _make_action(Order.Status.CANCELLED, "Cancel selected orders (returns stock if confirmed)"),
    ]

    def has_add_permission(self, request):
        return False


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ["tran_id", "order", "method", "amount", "status", "created_at"]
    list_filter = ["status", "method"]
    search_fields = ["tran_id", "order__number"]
