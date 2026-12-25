"""
aamarPay payment gateway, sandbox mode (free test payments, no real money).

aamarPay publishes a public test store, so no account is needed for the demo:
    store_id = aamarpaytest, signature_key = dbb74894e82415a2f7ff0ec3a97e4183
Docs: https://aamarpay.readme.io

1. init_payment() -> POST the order to jsonpost.php, get payment_url, send the customer there
2. the customer pays on aamarPay's test page (card, bKash, Nagad, Rocket ...)
3. aamarPay sends the customer back to our success / fail / cancel URL
4. verify()       -> we ALWAYS ask aamarPay (trxcheck) before marking the order paid
"""
import uuid

import requests
from django.conf import settings
from django.urls import reverse


class PaymentError(Exception):
    pass


def is_configured():
    cfg = settings.AAMARPAY
    return bool(cfg["ENABLED"] and cfg["STORE_ID"] and cfg["SIGNATURE_KEY"])


def _base():
    return "https://sandbox.aamarpay.com" if settings.AAMARPAY["SANDBOX"] else "https://secure.aamarpay.com"


def new_tran_id(order):
    return f"{order.number}-{uuid.uuid4().hex[:6].upper()}"


def init_payment(request, order, payment):
    cfg = settings.AAMARPAY
    build = request.build_absolute_uri
    body = {
        "store_id": cfg["STORE_ID"],
        "signature_key": cfg["SIGNATURE_KEY"],
        "tran_id": payment.tran_id,
        "amount": f"{order.total:.2f}",
        "currency": "BDT",
        "desc": f"CarePath order {order.number}",
        "cus_name": order.full_name,
        "cus_email": order.user.email,
        "cus_phone": order.phone,
        "cus_add1": order.address[:100],
        "cus_city": "Dhaka",
        "cus_country": "Bangladesh",
        "success_url": build(reverse("orders:aamarpay_return")),
        "fail_url": build(reverse("orders:aamarpay_return")),
        "cancel_url": build(reverse("orders:aamarpay_cancel")) + f"?tran_id={payment.tran_id}",
        "opt_a": order.number,
        "type": "json",
    }
    try:
        r = requests.post(f"{_base()}/jsonpost.php", json=body, timeout=20)
        data = r.json()
    except (requests.RequestException, ValueError) as exc:
        raise PaymentError(f"Could not reach aamarPay: {exc}") from exc
    url = data.get("payment_url") if isinstance(data, dict) else None
    if not url:
        raise PaymentError(str(data)[:200] or "Payment session could not be created.")
    payment.gateway_response = {"init": {"result": data.get("result")}}
    payment.save(update_fields=["gateway_response"])
    return url


def verify(tran_id):
    """Ask aamarPay for the real status of a transaction."""
    cfg = settings.AAMARPAY
    params = {"request_id": tran_id, "store_id": cfg["STORE_ID"], "signature_key": cfg["SIGNATURE_KEY"], "type": "json"}
    try:
        r = requests.get(f"{_base()}/api/v1/trxcheck/request.php", params=params, timeout=20)
        return r.json()
    except (requests.RequestException, ValueError) as exc:
        raise PaymentError(f"Verification failed: {exc}") from exc
