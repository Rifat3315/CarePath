from decimal import Decimal

from django.urls import reverse

from accounts.models import User
from catalog.models import Product
from core.tests.base import PortalTestCase
from orders.models import InsufficientStock, Order


class OrderFlowTest(PortalTestCase):
    def setUp(self):
        self.user = User.objects.create_user("o@test.com", "Pass-word-123", full_name="Order Tester")
        self.client.force_login(self.user)
        self.product = Product.objects.get(slug="guava-peyara")
        self.product.stock = 5
        self.product.save()

    def place(self, qty=2):
        self.client.post(reverse("orders:cart_add", args=[self.product.pk]), {"quantity": qty})
        r = self.client.post(reverse("orders:checkout"), {
            "full_name": "Order Tester", "phone": "01712345678", "address": "Road 1, Dhaka", "payment_method": "cod",
        })
        self.assertEqual(r.status_code, 302)
        return Order.objects.latest("created_at")

    def test_checkout_creates_pending_order_without_touching_stock(self):
        order = self.place(2)
        self.assertEqual(order.status, "pending")
        self.assertEqual(order.items.count(), 1)
        self.assertEqual(order.subtotal, self.product.price * 2)
        self.assertEqual(order.total, order.subtotal + Decimal("60"))
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 5)  # stock only changes on confirmation

    def test_confirm_reduces_and_cancel_restores_stock(self):
        order = self.place(2)
        order.set_status("confirmed")
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 3)
        order.set_status("cancelled")
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 5)
        self.assertEqual(order.events.count(), 2)

    def test_cannot_oversell(self):
        order = self.place(5)
        Product.objects.filter(pk=self.product.pk).update(stock=1)
        with self.assertRaises(InsufficientStock):
            order.set_status("confirmed")
        order.refresh_from_db()
        self.assertEqual(order.status, "pending")

    def test_invalid_transition(self):
        order = self.place(1)
        with self.assertRaises(ValueError):
            order.set_status("delivered")

    def test_customer_can_cancel_pending_and_view_invoice(self):
        order = self.place(1)
        self.assertEqual(self.client.get(reverse("orders:invoice", args=[order.number])).status_code, 200)
        self.client.post(reverse("orders:cancel", args=[order.number]))
        order.refresh_from_db()
        self.assertEqual(order.status, "cancelled")

    def test_other_users_cannot_see_order(self):
        order = self.place(1)
        other = User.objects.create_user("x@test.com", "Pass-word-123", full_name="X")
        self.client.force_login(other)
        self.assertEqual(self.client.get(order.get_absolute_url()).status_code, 404)

    def test_free_delivery_threshold(self):
        bp = Product.objects.get(slug="digital-bp-monitor")
        self.client.post(reverse("orders:cart_add", args=[bp.pk]), {"quantity": 1})
        self.client.post(reverse("orders:checkout"), {"full_name": "T", "phone": "01712345678", "address": "Dhaka", "payment_method": "cod"})
        self.assertEqual(Order.objects.latest("created_at").delivery_fee, Decimal("0"))


SSL_TEST = {"STORE_ID": "testbox", "STORE_PASSWORD": "qwerty", "SANDBOX": True}


class SSLCommerzSandboxTest(PortalTestCase):
    """SSLCommerz with the HTTP calls mocked (no network needed)."""

    def setUp(self):
        self.user = User.objects.create_user("s@test.com", "Pass-word-123", full_name="SSL Tester")
        self.client.force_login(self.user)
        self.product = Product.objects.get(slug="guava-peyara")
        self.product.stock = 5
        self.product.save()

    def checkout_online(self):
        from unittest import mock
        with self.settings(SSLCOMMERZ=SSL_TEST):
            self.client.post(reverse("orders:cart_add", args=[self.product.pk]), {"quantity": 2})
            self.client.post(reverse("orders:checkout"), {
                "full_name": "SSL Tester", "phone": "01712345678", "address": "Uttara, Dhaka", "payment_method": "sslcommerz"})
            self.order = Order.objects.latest("created_at")
            with mock.patch("orders.sslcommerz.init_payment", return_value="https://sandbox.sslcommerz.com/pay/x"):
                r = self.client.get(reverse("orders:pay", args=[self.order.number]))
            self.assertEqual(r["Location"], "https://sandbox.sslcommerz.com/pay/x")
        self.payment = self.order.payments.latest("id")

    def success(self, status="VALID", amount=None):
        from unittest import mock
        answer = {"status": status, "amount": str(amount if amount is not None else self.payment.amount), "tran_id": self.payment.tran_id}
        with self.settings(SSLCOMMERZ=SSL_TEST), mock.patch("orders.sslcommerz.validate", return_value=answer) as v:
            self.client.post(reverse("orders:ssl_success"), {"tran_id": self.payment.tran_id, "val_id": "VAL1"})
        return v

    def test_checkout_offers_sslcommerz_only_when_configured(self):
        self.client.post(reverse("orders:cart_add", args=[self.product.pk]), {"quantity": 1})
        with self.settings(SSLCOMMERZ={"STORE_ID": "", "STORE_PASSWORD": "", "SANDBOX": True}):
            r = self.client.get(reverse("orders:checkout"))
        self.assertNotContains(r, 'value="sslcommerz"')
        self.assertContains(r, 'value="cod"')
        with self.settings(SSLCOMMERZ=SSL_TEST):
            r = self.client.get(reverse("orders:checkout"))
        self.assertContains(r, 'value="sslcommerz"')

    def test_verified_payment_confirms_order_and_reduces_stock(self):
        self.checkout_online()
        self.success()
        self.order.refresh_from_db()
        self.assertEqual(self.order.payment_status, "paid")
        self.assertEqual(self.order.status, "confirmed")
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 3)

    def test_wrong_amount_is_rejected(self):
        self.checkout_online()
        self.success(amount="1.00")
        self.order.refresh_from_db()
        self.assertNotEqual(self.order.payment_status, "paid")
        self.assertEqual(self.order.status, "pending")

    def test_success_twice_does_not_pay_twice(self):
        self.checkout_online()
        self.success()
        v = self.success()
        v.assert_not_called()  # already valid: no second validation, no second stock reduction
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 3)
