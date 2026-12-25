from unittest import mock
from decimal import Decimal

from django.test import override_settings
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


AAMARPAY_ON = {"ENABLED": True, "STORE_ID": "aamarpaytest", "SIGNATURE_KEY": "k", "SANDBOX": True}
SSL_OFF = {"ENABLED": False, "STORE_ID": "", "STORE_PASSWORD": "", "SANDBOX": True}


@override_settings(AAMARPAY=AAMARPAY_ON)
class OnlinePaymentTest(PortalTestCase):
    """aamarPay sandbox (mocked, no internet in tests) and the built-in demo payment."""

    def place_order(self, method):
        from catalog.models import Product
        from django.contrib.auth import get_user_model
        user = get_user_model().objects.create_user("payer@example.com", "Pay@12345", full_name="Payer")
        self.client.force_login(user)
        product = Product.objects.filter(stock__gt=5).first()
        self.client.post(reverse("orders:cart_add", args=[product.pk]), {"quantity": 1})
        self.client.post(reverse("orders:checkout"), {"full_name": "Payer", "phone": "01712345678",
                                                      "address": "Uttara, Dhaka", "note": "", "payment_method": method})
        return Order.objects.get(user=user), product

    def test_checkout_dropdown_has_cod_and_sslcommerz_by_default(self):
        from orders.forms import CheckoutForm
        with self.settings(AAMARPAY={**AAMARPAY_ON, "ENABLED": False}):
            values = [c[0] for c in CheckoutForm().fields["payment_method"].choices]
        self.assertEqual(values[:2], ["cod", "sslcommerz"])

    def test_checkout_offers_aamarpay_in_a_dropdown(self):
        from orders.forms import CheckoutForm
        form = CheckoutForm()
        self.assertEqual(form.fields["payment_method"].widget.__class__.__name__, "Select")
        self.assertIn("aamarpay", [c[0] for c in form.fields["payment_method"].choices])

    def test_aamarpay_success_is_verified_before_marking_paid(self):
        with mock.patch("orders.aamarpay.init_payment", return_value="https://sandbox.aamarpay.com/paynow.php?track=1"):
            order, product = self.place_order("aamarpay")
            res = self.client.get(reverse("orders:pay", args=[order.number]))
        self.assertRedirects(res, "https://sandbox.aamarpay.com/paynow.php?track=1", fetch_redirect_response=False)
        payment = order.payments.get()
        answer = {"pay_status": "Successful", "mer_txnid": payment.tran_id, "amount": str(order.total), "pg_txnid": "AAM1"}
        with mock.patch("orders.aamarpay.verify", return_value=answer):
            self.client.post(reverse("orders:aamarpay_return"), {"mer_txnid": payment.tran_id, "pay_status": "Successful"})
        order.refresh_from_db()
        self.assertEqual(order.payment_status, Order.PaymentStatus.PAID)
        self.assertEqual(order.status, Order.Status.CONFIRMED)

    def test_aamarpay_fake_success_is_rejected(self):
        with mock.patch("orders.aamarpay.init_payment", return_value="https://sandbox.aamarpay.com/x"):
            order, _ = self.place_order("aamarpay")
            self.client.get(reverse("orders:pay", args=[order.number]))
        payment = order.payments.get()
        with mock.patch("orders.aamarpay.verify", return_value={"pay_status": "Failed", "mer_txnid": payment.tran_id}):
            self.client.post(reverse("orders:aamarpay_return"), {"mer_txnid": payment.tran_id, "pay_status": "Successful"})
        order.refresh_from_db()
        self.assertNotEqual(order.payment_status, Order.PaymentStatus.PAID)

    def test_demo_payment_card_and_wallet(self):
        with self.settings(AAMARPAY={"ENABLED": False, "STORE_ID": "", "SIGNATURE_KEY": "", "SANDBOX": True}, SSLCOMMERZ=SSL_OFF):
            order, _ = self.place_order("demo")
            url = reverse("orders:demo_pay", args=[order.number])
            bad = self.client.post(url, {"wallet": "card", "card_number": "1234", "expiry": "01/20", "cvc": "1"})
            self.assertContains(bad, "Enter a valid card number.")
            self.client.post(url, {"wallet": "card", "card_number": "4000 0000 0000 0002", "expiry": "12/40", "cvc": "123"})
            order.refresh_from_db()
            self.assertNotEqual(order.payment_status, Order.PaymentStatus.PAID)
            self.client.post(url, {"wallet": "bkash", "account": "01712345678", "otp": "123456"})
            order.refresh_from_db()
            self.assertEqual(order.payment_status, Order.PaymentStatus.PAID)
            self.assertNotIn("4000000000000002", str(list(order.payments.values_list("gateway_response", flat=True))))


BKASH_TEST = {"APP_KEY": "k", "APP_SECRET": "s", "USERNAME": "u", "PASSWORD": "p", "SANDBOX": True}


class BkashSandboxTest(PortalTestCase):
    place_order = OnlinePaymentTest.place_order

    """bKash with the HTTP calls mocked (no network needed)."""

    def test_bkash_payment_is_executed_on_the_server_before_marking_paid(self):
        with self.settings(BKASH=BKASH_TEST), \
                mock.patch("orders.bkash.create_payment", return_value=("PAY1", "https://sandbox.bka.sh/pay/PAY1")):
            order, _ = self.place_order("bkash")
            res = self.client.get(reverse("orders:pay", args=[order.number]))
            self.assertRedirects(res, "https://sandbox.bka.sh/pay/PAY1", fetch_redirect_response=False)
            payment = order.payments.get()
            done = {"transactionStatus": "Completed", "amount": str(order.total), "trxID": "TRX1",
                    "merchantInvoiceNumber": payment.tran_id}
            with mock.patch("orders.bkash.execute_payment", return_value=done):
                self.client.get(reverse("orders:bkash_callback"), {"paymentID": "PAY1", "status": "success"})
        order.refresh_from_db()
        self.assertEqual(order.payment_status, Order.PaymentStatus.PAID)

    def test_bkash_success_link_alone_is_not_trusted(self):
        with self.settings(BKASH=BKASH_TEST), \
                mock.patch("orders.bkash.create_payment", return_value=("PAY2", "https://sandbox.bka.sh/pay/PAY2")):
            order, _ = self.place_order("bkash")
            self.client.get(reverse("orders:pay", args=[order.number]))
            with mock.patch("orders.bkash.execute_payment", return_value={"transactionStatus": "Initiated"}), \
                    mock.patch("orders.bkash.query_payment", return_value={"transactionStatus": "Initiated"}):
                self.client.get(reverse("orders:bkash_callback"), {"paymentID": "PAY2", "status": "success"})
        order.refresh_from_db()
        self.assertNotEqual(order.payment_status, Order.PaymentStatus.PAID)
