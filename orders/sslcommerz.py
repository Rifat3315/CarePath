"""
SSLCommerz payment gateway (sandbox mode = free test payments, no real money).

Docs: https://developer.sslcommerz.com/doc/v4/
1. init_payment()  -> POST session request, get GatewayPageURL, redirect the customer there
2. customer pays on SSLCommerz test page
3. SSLCommerz POSTs back to our success / fail / cancel URLs (and IPN)
4. validate()      -> we ALWAYS re-validate val_id with SSLCommerz before marking the order paid
"""
import uuid

import requests
from django.conf import settings
from django.urls import reverse


class PaymentError(Exception):
    pass


def is_configured():
    cfg = settings.SSLCOMMERZ
    return bool(cfg.get("ENABLED", True) and cfg["STORE_ID"] and cfg["STORE_PASSWORD"])


def _base():
    return "https://sandbox.sslcommerz.com" if settings.SSLCOMMERZ["SANDBOX"] else "https://securepay.sslcommerz.com"


def new_tran_id(order):
    return f"{order.number}-{uuid.uuid4().hex[:6].upper()}"


def init_payment(request, order, payment):
    cfg = settings.SSLCOMMERZ
    build = request.build_absolute_uri
    data = {
        "store_id": cfg["STORE_ID"],
        "store_passwd": cfg["STORE_PASSWORD"],
        "total_amount": f"{order.total:.2f}",
        "currency": "BDT",
        "tran_id": payment.tran_id,
        "success_url": build(reverse("orders:ssl_success")),
        "fail_url": build(reverse("orders:ssl_fail")),
        "cancel_url": build(reverse("orders:ssl_cancel")),
        "ipn_url": build(reverse("orders:ssl_ipn")),
        "cus_name": order.full_name,
        "cus_email": order.user.email,
        "cus_phone": order.phone,
        "cus_add1": order.address[:100],
        "cus_city": "Dhaka",
        "cus_country": "Bangladesh",
        "shipping_method": "NO",
        "num_of_item": order.items.count(),
        "product_name": ", ".join(i.product_name for i in order.items.all())[:250],
        "product_category": "Health food",
        "product_profile": "general",
        "value_a": order.number,
    }
    try:
        r = requests.post(f"{_base()}/gwprocess/v4/api.php", data=data, timeout=20)
        body = r.json()
    except (requests.RequestException, ValueError) as exc:
        raise PaymentError(f"Could not reach SSLCommerz: {exc}") from exc
    if body.get("status") != "SUCCESS" or not body.get("GatewayPageURL"):
        raise PaymentError(body.get("failedreason") or "Payment session could not be created.")
    payment.gateway_response = {"init": {k: body.get(k) for k in ("status", "sessionkey")}}
    payment.save(update_fields=["gateway_response"])
    return body["GatewayPageURL"]


def validate(val_id):
    cfg = settings.SSLCOMMERZ
    params = {"val_id": val_id, "store_id": cfg["STORE_ID"], "store_passwd": cfg["STORE_PASSWORD"], "format": "json"}
    try:
        r = requests.get(f"{_base()}/validator/api/validationserverAPI.php", params=params, timeout=20)
        return r.json()
    except (requests.RequestException, ValueError) as exc:
        raise PaymentError(f"Validation failed: {exc}") from exc
