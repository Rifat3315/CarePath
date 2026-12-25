"""
bKash Tokenized Checkout (sandbox mode = free test payments with a test wallet, no real money).

Docs: https://developer.bka.sh/docs/tokenized-checkout-process-overview
1. grant_token()     -> id_token (cached ~50 min; bKash tokens live 1 hour)
2. create_payment()  -> paymentID + bkashURL; redirect the customer to bkashURL
3. customer enters wallet number, OTP and PIN on the bKash page
4. bKash redirects to our callbackURL?paymentID=...&status=success|failure|cancel
5. execute_payment() -> transactionStatus "Completed" + trxID. We ALWAYS execute (server side)
   before marking an order paid; the callback "status" alone is never trusted.
6. query_payment()   -> used when execute times out, to learn the real state.
"""
import uuid

import requests
from django.conf import settings
from django.core.cache import cache

SANDBOX_BASE = "https://tokenized.sandbox.bka.sh/v1.2.0-beta/tokenized/checkout"
LIVE_BASE = "https://tokenized.pay.bka.sh/v1.2.0-beta/tokenized/checkout"
TOKEN_CACHE_KEY = "bkash-id-token"


class BkashError(Exception):
    pass


def is_configured():
    c = settings.BKASH
    return all(c.get(k) for k in ("APP_KEY", "APP_SECRET", "USERNAME", "PASSWORD"))


def new_tran_id(order):
    return f"{order.number}-{uuid.uuid4().hex[:6].upper()}"


def _base():
    return SANDBOX_BASE if settings.BKASH["SANDBOX"] else LIVE_BASE


def _post(path, json, headers):
    try:
        r = requests.post(f"{_base()}/{path}", json=json, headers={"Accept": "application/json", **headers}, timeout=30)
        return r.json()
    except (requests.RequestException, ValueError) as exc:
        raise BkashError(f"Could not reach bKash: {exc}") from exc


def grant_token():
    token = cache.get(TOKEN_CACHE_KEY)
    if token:
        return token
    c = settings.BKASH
    body = _post("token/grant", {"app_key": c["APP_KEY"], "app_secret": c["APP_SECRET"]},
                 {"username": c["USERNAME"], "password": c["PASSWORD"]})
    token = body.get("id_token")
    if not token:
        raise BkashError(body.get("statusMessage") or body.get("msg") or "Could not get a bKash token.")
    cache.set(TOKEN_CACHE_KEY, token, 50 * 60)
    return token


def _auth():
    return {"Authorization": grant_token(), "X-APP-Key": settings.BKASH["APP_KEY"]}


def create_payment(order, payment, callback_url):
    body = _post("create", {
        "mode": "0011",
        "payerReference": order.phone or order.number,
        "callbackURL": callback_url,
        "amount": f"{order.total:.2f}",
        "currency": "BDT",
        "intent": "sale",
        "merchantInvoiceNumber": payment.tran_id,
    }, _auth())
    if body.get("statusCode") != "0000" or not body.get("bkashURL"):
        raise BkashError(body.get("statusMessage") or "bKash payment could not be created.")
    return body["paymentID"], body["bkashURL"]


def execute_payment(payment_id):
    return _post("execute", {"paymentID": payment_id}, _auth())


def query_payment(payment_id):
    return _post("payment/status", {"paymentID": payment_id}, _auth())
