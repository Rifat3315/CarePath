import uuid
from decimal import Decimal

from django.conf import settings
from django.db import models, transaction
from django.urls import reverse
from django.utils import timezone


class InsufficientStock(Exception):
    pass


class Order(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        CONFIRMED = "confirmed", "Confirmed"
        SHIPPED = "shipped", "Shipped"
        DELIVERED = "delivered", "Delivered"
        CANCELLED = "cancelled", "Cancelled"

    class PaymentMethod(models.TextChoices):
        COD = "cod", "Cash on delivery"
        AAMARPAY = "aamarpay", "Online (aamarPay)"
        BKASH = "bkash", "bKash"
        DEMO = "demo", "Online (demo payment)"
        SSLCOMMERZ = "sslcommerz", "Online (SSLCommerz)"

        @classmethod
        def online(cls):
            return {cls.AAMARPAY, cls.BKASH, cls.DEMO, cls.SSLCOMMERZ}

    class PaymentStatus(models.TextChoices):
        UNPAID = "unpaid", "Unpaid"
        PAID = "paid", "Paid"
        FAILED = "failed", "Failed"
        REFUNDED = "refunded", "Refunded"

    STOCK_HOLDING = {Status.CONFIRMED, Status.SHIPPED, Status.DELIVERED}
    NEXT_STATUS = {
        Status.PENDING: [Status.CONFIRMED, Status.CANCELLED],
        Status.CONFIRMED: [Status.SHIPPED, Status.CANCELLED],
        Status.SHIPPED: [Status.DELIVERED],
        Status.DELIVERED: [],
        Status.CANCELLED: [],
    }

    number = models.CharField(max_length=20, unique=True, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="orders")
    full_name = models.CharField(max_length=150)
    phone = models.CharField(max_length=20)
    address = models.TextField()
    note = models.CharField(max_length=255, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    payment_method = models.CharField(max_length=12, choices=PaymentMethod.choices, default=PaymentMethod.COD)
    payment_status = models.CharField(max_length=10, choices=PaymentStatus.choices, default=PaymentStatus.UNPAID)
    subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    delivery_fee = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal("60.00"))
    total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Order {self.number}"

    def save(self, *args, **kwargs):
        if not self.number:
            self.number = timezone.now().strftime("HP%y%m%d") + uuid.uuid4().hex[:6].upper()
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("orders:detail", args=[self.number])

    def recalculate(self):
        self.subtotal = sum((i.line_total for i in self.items.all()), Decimal("0"))
        self.total = self.subtotal + self.delivery_fee
        self.save(update_fields=["subtotal", "total", "updated_at"])

    def can_change_to(self, status):
        return status in self.NEXT_STATUS.get(self.status, [])

    # ------------------------------------------------------------------
    # Stock rule: stock is reduced ONLY when an order is confirmed, and
    # returned if a confirmed order is cancelled. Rows are locked so two
    # admins cannot oversell the same item.
    # ------------------------------------------------------------------
    @transaction.atomic
    def set_status(self, new_status, by=None, note=""):
        from catalog.models import Product

        order = Order.objects.select_for_update().get(pk=self.pk)
        if new_status == order.status:
            return order
        if not order.can_change_to(new_status):
            raise ValueError(f"Cannot change order from {order.get_status_display()} to {new_status}.")

        was_holding = order.status in self.STOCK_HOLDING
        will_hold = new_status in self.STOCK_HOLDING
        items = list(order.items.select_related("product"))
        products = {p.pk: p for p in Product.objects.select_for_update().filter(pk__in=[i.product_id for i in items])}

        if will_hold and not was_holding:
            short = [i.product.name for i in items if products[i.product_id].stock < i.quantity]
            if short:
                raise InsufficientStock("Not enough stock for: " + ", ".join(short))
            for i in items:
                p = products[i.product_id]
                p.stock -= i.quantity
                p.save(update_fields=["stock"])
        elif was_holding and not will_hold:
            for i in items:
                p = products[i.product_id]
                p.stock += i.quantity
                p.save(update_fields=["stock"])

        old = order.status
        order.status = new_status
        if new_status == self.Status.DELIVERED and order.payment_method == self.PaymentMethod.COD:
            order.payment_status = self.PaymentStatus.PAID
        order.save(update_fields=["status", "payment_status", "updated_at"])
        OrderEvent.objects.create(order=order, from_status=old, to_status=new_status, by=by, note=note)
        self.refresh_from_db()
        return order


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey("catalog.Product", on_delete=models.PROTECT, related_name="order_items")
    product_name = models.CharField(max_length=150)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField()

    def __str__(self):
        return f"{self.quantity} × {self.product_name}"

    @property
    def line_total(self):
        return self.unit_price * self.quantity


class OrderEvent(models.Model):
    """Audit trail of status changes."""

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="events")
    from_status = models.CharField(max_length=12)
    to_status = models.CharField(max_length=12)
    by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    note = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]


class Payment(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="payments")
    method = models.CharField(max_length=12, choices=Order.PaymentMethod.choices)
    tran_id = models.CharField(max_length=40, unique=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(max_length=12, default="initiated")  # initiated, valid, failed, cancelled
    val_id = models.CharField(max_length=80, blank=True)
    gateway_response = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.tran_id} ({self.status})"
