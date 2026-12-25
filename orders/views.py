from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import HttpResponse, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from core.i18n import loc, tr

from catalog.models import Product
from recommender.engine import recommend_for_user
from recommender.models import RecommendationEvent
from recommender.tracking import log_impressions


from . import aamarpay, bkash, demo_gateway, sslcommerz
from .cart import Cart
from .forms import CheckoutForm
from .models import InsufficientStock, Order, OrderItem, Payment
from .notifications import order_email

DELIVERY_FEE = Decimal("60.00")
FREE_DELIVERY_FROM = Decimal("1500.00")


def delivery_fee(subtotal):
    return Decimal("0") if subtotal >= FREE_DELIVERY_FROM or subtotal == 0 else DELIVERY_FEE


# ---------------------------------------------------------------------------
# Cart
# ---------------------------------------------------------------------------
def cart_detail(request):
    cart = Cart(request)
    lines = cart.lines()
    subtotal = cart.subtotal(lines)
    fee = delivery_fee(subtotal)
    suggestions = recommend_for_user(request.user, limit=4, extra_history=cart.product_ids()) if lines else []
    log_impressions(request, suggestions, RecommendationEvent.Source.FOR_YOU)
    return render(request, "orders/cart.html", {
        "lines": lines, "subtotal": subtotal, "fee": fee, "total": subtotal + fee,
        "free_from": FREE_DELIVERY_FROM, "suggestions": suggestions,
    })


@require_POST
def cart_add(request, product_id):
    product = get_object_or_404(Product.objects.available(), pk=product_id)
    cart = Cart(request)
    qty = int(request.POST.get("quantity", 1) or 1)
    htmx = request.headers.get("HX-Request")
    if not product.in_stock:
        if not htmx:
            messages.error(request, tr("Sorry, {name} is out of stock.").format(name=loc(product, "name")))
    else:
        new_qty = cart.add(product, qty)
        if not htmx:
            messages.success(request, tr("Added {name} to your cart.").format(name=loc(product, "name")))
    if htmx:
        return render(request, "orders/_cart_badge.html", {"cart_count": len(cart)})
    return redirect(request.POST.get("next") or "orders:cart")


@require_POST
def cart_update(request, product_id):
    product = get_object_or_404(Product, pk=product_id)
    Cart(request).add(product, int(request.POST.get("quantity", 1) or 0), replace=True)
    return redirect("orders:cart")


@require_POST
def cart_remove(request, product_id):
    Cart(request).remove(product_id)
    return redirect("orders:cart")


# ---------------------------------------------------------------------------
# Checkout
# ---------------------------------------------------------------------------
@login_required
def checkout(request):
    cart = Cart(request)
    lines = cart.lines()
    if not lines:
        messages.info(request, tr("Your cart is empty."))
        return redirect("catalog:list")
    subtotal = cart.subtotal(lines)
    fee = delivery_fee(subtotal)
    user = request.user
    form = CheckoutForm(request.POST or None, initial={"full_name": user.full_name, "phone": user.phone, "address": user.address})

    if request.method == "POST" and form.is_valid():
        short = [l["product"].name for l in lines if l["quantity"] > l["product"].stock]
        if short:
            messages.error(request, tr("Not enough stock for: {items}. Please update your cart.").format(items=", ".join(short)))
            return redirect("orders:cart")
        with transaction.atomic():
            order = form.save(commit=False)
            order.user = user
            order.delivery_fee = fee
            order.save()
            OrderItem.objects.bulk_create([
                OrderItem(order=order, product=l["product"], product_name=l["product"].name,
                          unit_price=l["product"].price, quantity=l["quantity"]) for l in lines
            ])
            order.recalculate()
        if not user.phone or not user.address:
            user.phone = user.phone or order.phone
            user.address = user.address or order.address
            user.save(update_fields=["phone", "address"])
        cart.clear()

        if order.payment_method in Order.PaymentMethod.online():
            return redirect("orders:pay", number=order.number)
        order_email(order, f"Order {order.number} received")
        messages.success(request, tr("Order {number} placed! We will confirm it soon. Pay cash on delivery.").format(number=order.number))
        return redirect(order)

    return render(request, "orders/checkout.html", {
        "form": form, "lines": lines, "subtotal": subtotal, "fee": fee, "total": subtotal + fee,
    })


# ---------------------------------------------------------------------------
# Orders
# ---------------------------------------------------------------------------
@login_required
def order_list(request):
    orders = request.user.orders.prefetch_related("items")
    return render(request, "orders/order_list.html", {"orders": orders})


@login_required
def order_detail(request, number):
    order = get_object_or_404(Order.objects.prefetch_related("items__product", "events"), number=number, user=request.user)
    steps = [Order.Status.PENDING, Order.Status.CONFIRMED, Order.Status.SHIPPED, Order.Status.DELIVERED]
    current = steps.index(order.status) if order.status in steps else -1
    return render(request, "orders/order_detail.html", {
        "order": order, "steps": [(s, Order.Status(s).label, i <= current) for i, s in enumerate(steps)],
        "can_pay": order.payment_status != Order.PaymentStatus.PAID and order.status == Order.Status.PENDING
                   and _gateway_ready(order.payment_method),
    })


@login_required
def invoice(request, number):
    order = get_object_or_404(Order.objects.prefetch_related("items"), number=number, user=request.user)
    return render(request, "orders/invoice.html", {"order": order})


@login_required
@require_POST
def cancel_order(request, number):
    order = get_object_or_404(Order, number=number, user=request.user)
    if order.status != Order.Status.PENDING:
        messages.error(request, tr("Only pending orders can be cancelled online. Please contact us."))
    else:
        order.set_status(Order.Status.CANCELLED, by=request.user, note="Cancelled by customer")
        messages.success(request, tr("Order {number} was cancelled.").format(number=order.number))
    return redirect(order)


# ---------------------------------------------------------------------------
# Online payment: SSLCommerz sandbox
# ---------------------------------------------------------------------------
def _gateway_ready(method):
    if method == Order.PaymentMethod.DEMO:
        return True
    if method == Order.PaymentMethod.AAMARPAY:
        return aamarpay.is_configured()
    if method == Order.PaymentMethod.BKASH:
        return bkash.is_configured()
    return method == Order.PaymentMethod.SSLCOMMERZ and sslcommerz.is_configured()


@login_required
def pay(request, number):
    order = get_object_or_404(Order, number=number, user=request.user)
    if order.payment_status == Order.PaymentStatus.PAID or not _gateway_ready(order.payment_method):
        return redirect(order)
    if order.payment_method == Order.PaymentMethod.DEMO:
        return redirect("orders:demo_pay", number=order.number)
    if order.payment_method == Order.PaymentMethod.BKASH:
        payment = Payment.objects.create(order=order, method=order.payment_method,
                                         tran_id=bkash.new_tran_id(order), amount=order.total)
        try:
            payment_id, url = bkash.create_payment(order, payment, request.build_absolute_uri(reverse("orders:bkash_callback")))
        except bkash.BkashError as exc:
            payment.status = "failed"
            payment.gateway_response = {"error": str(exc)}
            payment.save(update_fields=["status", "gateway_response"])
            messages.error(request, tr("Online payment is not available right now. You can retry or choose cash on delivery."))
            return redirect(order)
        payment.val_id = payment_id
        payment.save(update_fields=["val_id"])
        return redirect(url)
    if order.payment_method == Order.PaymentMethod.AAMARPAY:
        payment = Payment.objects.create(order=order, method=order.payment_method,
                                         tran_id=aamarpay.new_tran_id(order), amount=order.total)
        try:
            return redirect(aamarpay.init_payment(request, order, payment))
        except aamarpay.PaymentError as exc:
            payment.status = "failed"
            payment.gateway_response = {"error": str(exc)}
            payment.save(update_fields=["status", "gateway_response"])
            messages.error(request, tr("Online payment is not available right now. You can retry or choose cash on delivery."))
            return redirect(order)
    payment = Payment.objects.create(order=order, method=order.payment_method,
                                     tran_id=sslcommerz.new_tran_id(order), amount=order.total)
    try:
        url = sslcommerz.init_payment(request, order, payment)
    except sslcommerz.PaymentError as exc:
        payment.status = "failed"
        payment.save(update_fields=["status"])
        messages.error(request, tr("Online payment is not available right now. You can retry or choose cash on delivery."))
        return redirect(order)
    return redirect(url)


def _mark_paid(payment, reference):
    """Mark the order paid and confirmed (reduces stock). Returns an error message or None."""
    order = payment.order
    order.payment_status = Order.PaymentStatus.PAID
    order.save(update_fields=["payment_status", "updated_at"])
    try:
        order.set_status(Order.Status.CONFIRMED, note=f"Paid online ({reference})")
    except (InsufficientStock, ValueError) as exc:
        return f"Paid, but the order needs manual review: {exc}"
    order_email(order, f"Payment received for order {order.number}")
    return None


def _finish_payment(tran_id, val_id):
    """Validate with SSLCommerz and mark the order paid + confirmed. Safe to call twice (success + IPN)."""
    payment = Payment.objects.select_related("order").filter(tran_id=tran_id).first()
    if payment is None:
        return None, "Unknown transaction."
    if payment.status == "valid":
        return payment, None
    data = sslcommerz.validate(val_id)
    payment.gateway_response = {**payment.gateway_response, "validation": data}
    ok = data.get("status") in {"VALID", "VALIDATED"} and Decimal(str(data.get("amount", "0"))) == payment.amount and data.get("tran_id") == tran_id
    payment.status = "valid" if ok else "failed"
    payment.val_id = val_id
    payment.save()
    if not ok:
        return payment, "Payment could not be verified."
    return payment, _mark_paid(payment, tran_id)


@csrf_exempt
@require_POST
def ssl_success(request):
    try:
        payment, error = _finish_payment(request.POST.get("tran_id", ""), request.POST.get("val_id", ""))
    except sslcommerz.PaymentError as exc:
        payment, error = None, str(exc)
    if payment is None:
        return HttpResponseBadRequest(error or "Invalid request")
    if error:
        messages.warning(request, tr(error))
    else:
        messages.success(request, tr("Payment successful! Your order is confirmed."))
    return redirect(payment.order)


@csrf_exempt
@require_POST
def ssl_fail(request):
    payment = Payment.objects.select_related("order").filter(tran_id=request.POST.get("tran_id", "")).first()
    if payment is None:
        return redirect("orders:list")
    payment.status = "failed"
    payment.save(update_fields=["status"])
    payment.order.payment_status = Order.PaymentStatus.FAILED
    payment.order.save(update_fields=["payment_status", "updated_at"])
    messages.error(request, tr("Payment failed. You can try again from the order page."))
    return redirect(payment.order)


@csrf_exempt
@require_POST
def ssl_cancel(request):
    payment = Payment.objects.select_related("order").filter(tran_id=request.POST.get("tran_id", "")).first()
    if payment is None:
        return redirect("orders:list")
    payment.status = "cancelled"
    payment.save(update_fields=["status"])
    messages.info(request, tr("Payment was cancelled."))
    return redirect(payment.order)


@csrf_exempt
@require_POST
def ssl_ipn(request):
    """Server-to-server notification from SSLCommerz (needs a public URL, e.g. on Render)."""
    if request.POST.get("status") == "VALID":
        try:
            _finish_payment(request.POST.get("tran_id", ""), request.POST.get("val_id", ""))
        except sslcommerz.PaymentError:
            return HttpResponse(status=502)
    return HttpResponse("OK")


# ---------------------------------------------------------------------------
# Online payment: built-in demo gateway (works offline, no real money)
# ---------------------------------------------------------------------------
@login_required
def demo_pay(request, number):
    order = get_object_or_404(Order, number=number, user=request.user)
    if order.payment_status == Order.PaymentStatus.PAID or order.payment_method != Order.PaymentMethod.DEMO \
            or order.status != Order.Status.PENDING:
        return redirect(order)

    wallet = request.POST.get("wallet", "card") if request.method == "POST" else "card"
    errors = {}
    if request.method == "POST":
        if "cancel" in request.POST:
            messages.info(request, tr("Payment was cancelled."))
            return redirect(order)
        result = demo_gateway.charge(wallet, request.POST)
        errors = result.errors
        if not errors:
            payment = Payment.objects.create(
                order=order, method=order.payment_method, tran_id=demo_gateway.new_tran_id(order),
                amount=order.total, status="valid" if result.ok else "failed",
                gateway_response={"wallet": wallet, "account": result.masked, "demo": True},
            )
            if not result.ok:
                messages.error(request, tr("Payment failed. You can try again from the order page."))
                return redirect(order)
            error = _mark_paid(payment, payment.tran_id)
            if error:
                messages.warning(request, tr(error))
            else:
                messages.success(request, tr("Payment successful! Your order is confirmed."))
            return redirect(order)

    return render(request, "orders/demo_pay.html", {
        "order": order, "wallet": wallet, "errors": errors, "data": request.POST,
        "wallets": [("card", tr("Card")), ("bkash", "bKash"), ("nagad", tr("Nagad"))],
    })


# ---------------------------------------------------------------------------
# Online payment: aamarPay sandbox
# ---------------------------------------------------------------------------
@csrf_exempt
def aamarpay_return(request):
    """aamarPay sends the customer here after paying (or failing). We re-check with aamarPay before trusting it."""
    tran_id = request.POST.get("mer_txnid") or request.GET.get("mer_txnid", "")
    payment = Payment.objects.select_related("order").filter(tran_id=tran_id, method=Order.PaymentMethod.AAMARPAY).first()
    if payment is None:
        return HttpResponseBadRequest("Unknown transaction.")
    if payment.status == "valid":
        return redirect(payment.order)
    try:
        data = aamarpay.verify(tran_id)
    except aamarpay.PaymentError:
        messages.warning(request, tr("Payment could not be verified."))
        return redirect(payment.order)
    ok = (isinstance(data, dict) and data.get("pay_status") == "Successful" and data.get("mer_txnid") == tran_id
          and Decimal(str(data.get("amount") or "0")) == payment.amount)
    payment.gateway_response = {**payment.gateway_response, "verify": data if isinstance(data, dict) else str(data)}
    payment.val_id = (data.get("pg_txnid") or "")[:80] if isinstance(data, dict) else ""
    payment.status = "valid" if ok else "failed"
    payment.save()
    if not ok:
        payment.order.payment_status = Order.PaymentStatus.FAILED
        payment.order.save(update_fields=["payment_status", "updated_at"])
        messages.error(request, tr("Payment failed. You can try again from the order page."))
        return redirect(payment.order)
    error = _mark_paid(payment, payment.val_id or tran_id)
    if error:
        messages.warning(request, tr(error))
    else:
        messages.success(request, tr("Payment successful! Your order is confirmed."))
    return redirect(payment.order)


@csrf_exempt
def aamarpay_cancel(request):
    tran_id = request.GET.get("tran_id") or request.POST.get("mer_txnid", "")
    payment = Payment.objects.select_related("order").filter(tran_id=tran_id, method=Order.PaymentMethod.AAMARPAY).first()
    if payment is None:
        return redirect("orders:list")
    if payment.status == "initiated":
        payment.status = "cancelled"
        payment.save(update_fields=["status"])
    messages.info(request, tr("Payment was cancelled."))
    return redirect(payment.order)


# ---------------------------------------------------------------------------
# Online payment: bKash Tokenized Checkout (sandbox)
# ---------------------------------------------------------------------------
def _fail(payment, status, order_status=Order.PaymentStatus.FAILED):
    payment.status = status
    payment.save(update_fields=["status", "gateway_response"])
    if order_status:
        payment.order.payment_status = order_status
        payment.order.save(update_fields=["payment_status", "updated_at"])


def bkash_callback(request):
    """bKash sends the customer here: ?paymentID=...&status=success|failure|cancel.
    The status in the link is never trusted: we always ask bKash to execute the payment first."""
    payment = Payment.objects.select_related("order").filter(
        method=Order.PaymentMethod.BKASH, val_id=request.GET.get("paymentID", "")).first()
    if payment is None:
        return HttpResponseBadRequest("Unknown bKash payment.")
    order = payment.order
    if payment.status == "valid":
        return redirect(order)
    status = request.GET.get("status", "")
    if status == "cancel":
        _fail(payment, "cancelled", order_status=None)
        messages.info(request, tr("Payment was cancelled."))
        return redirect(order)
    if status != "success":
        _fail(payment, "failed")
        messages.error(request, tr("Payment failed. You can try again from the order page."))
        return redirect(order)
    try:
        data = bkash.execute_payment(payment.val_id)
        if not data.get("transactionStatus"):  # execute timed out or already ran: ask bKash for the state
            data = bkash.query_payment(payment.val_id)
    except bkash.BkashError as exc:
        payment.gateway_response = {**payment.gateway_response, "error": str(exc)}
        payment.save(update_fields=["gateway_response"])
        messages.warning(request, tr("Payment could not be verified."))
        return redirect(order)
    payment.gateway_response = {**payment.gateway_response, "execute": data}
    ok = (data.get("transactionStatus") == "Completed"
          and Decimal(str(data.get("amount", "0"))) == payment.amount
          and data.get("merchantInvoiceNumber", payment.tran_id) == payment.tran_id)
    if not ok:
        _fail(payment, "failed")
        messages.error(request, tr("Payment failed. You can try again from the order page."))
        return redirect(order)
    payment.status = "valid"
    payment.save(update_fields=["status", "gateway_response"])
    error = _mark_paid(payment, f"bKash trxID {data.get('trxID', '')}")
    if error:
        messages.warning(request, tr(error))
    else:
        messages.success(request, tr("Payment successful! Your order is confirmed."))
    return redirect(order)
