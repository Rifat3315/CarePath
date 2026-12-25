"""
Demo payment gateway.

It works like a real gateway (check the details, approve or decline, return a transaction id) but runs
inside the project, so it needs no merchant account and no internet. No real money moves and card
numbers are never saved: only the last 4 digits are kept.

Test details
  Card:  4242 4242 4242 4242 (success), 4000 0000 0000 0002 (declined); any future expiry, any 3-digit CVC
  bKash / Nagad: any 11-digit number starting with 01, OTP 123456
"""
import re
import secrets
from dataclasses import dataclass, field
from datetime import date

DECLINED_CARD = "4000000000000002"
DEMO_OTP = "123456"


@dataclass
class Result:
    ok: bool = False
    masked: str = ""
    errors: dict = field(default_factory=dict)


def luhn_ok(number):
    """Standard card-number check digit (Luhn algorithm)."""
    total = 0
    for i, d in enumerate(reversed(number)):
        n = int(d)
        if i % 2 == 1:
            n = n * 2 - 9 if n > 4 else n * 2
        total += n
    return total % 10 == 0


def expiry_ok(text, today=None):
    m = re.fullmatch(r"\s*(\d{2})\s*/\s*(\d{2})\s*", text or "")
    if not m:
        return False
    month, year = int(m.group(1)), 2000 + int(m.group(2))
    today = today or date.today()
    return 1 <= month <= 12 and (year, month) >= (today.year, today.month)


def charge(wallet, data):
    result = Result()
    if wallet == "card":
        number = re.sub(r"\D", "", data.get("card_number", ""))
        if not (13 <= len(number) <= 19 and luhn_ok(number)):
            result.errors["card_number"] = "Enter a valid card number."
        if not expiry_ok(data.get("expiry", "")):
            result.errors["expiry"] = "Enter a valid expiry date (MM/YY)."
        if not re.fullmatch(r"\d{3,4}", data.get("cvc", "").strip()):
            result.errors["cvc"] = "Enter the 3-digit security code."
        if not result.errors:
            result.masked = "card •••• " + number[-4:]
            result.ok = number != DECLINED_CARD
    elif wallet in {"bkash", "nagad"}:
        account = re.sub(r"\D", "", data.get("account", ""))
        if not re.fullmatch(r"01[3-9]\d{8}", account):
            result.errors["account"] = "Enter an 11-digit mobile number starting with 01."
        if data.get("otp", "").strip() != DEMO_OTP:
            result.errors["otp"] = "Wrong code. In this demo the code is 123456."
        if not result.errors:
            result.masked = f"{wallet} •••• {account[-3:]}"
            result.ok = True
    else:
        result.errors["wallet"] = "Choose a payment method."
    return result


def new_tran_id(order):
    return f"DEMO-{order.number}-{secrets.token_hex(3).upper()}"
