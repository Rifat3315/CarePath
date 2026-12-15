"""
python manage.py check_payments

Tests the sandbox keys in .env against the real SSLCommerz sandbox server
(no money moves). Run it once after filling in .env.
"""
import uuid

import requests
from django.conf import settings
from django.core.management.base import BaseCommand

from orders import sslcommerz


class Command(BaseCommand):
    help = "Check the SSLCommerz sandbox credentials from .env"

    def ok(self, msg):
        self.stdout.write(self.style.SUCCESS("  OK    " + msg))

    def bad(self, msg):
        self.stdout.write(self.style.ERROR("  FAIL  " + msg))

    def handle(self, *args, **opts):
        self.stdout.write("Cash on delivery")
        self.ok("always available")

        self.stdout.write("\nSSLCommerz (%s)" % ("sandbox" if settings.SSLCOMMERZ["SANDBOX"] else "LIVE"))
        if not sslcommerz.is_configured():
            self.bad("SSLCOMMERZ_STORE_ID / SSLCOMMERZ_STORE_PASSWORD are empty in .env")
        else:
            cfg = settings.SSLCOMMERZ
            data = {
                "store_id": cfg["STORE_ID"], "store_passwd": cfg["STORE_PASSWORD"], "total_amount": "10.00",
                "currency": "BDT", "tran_id": "CHECK-" + uuid.uuid4().hex[:8].upper(),
                "success_url": "http://localhost:8000/", "fail_url": "http://localhost:8000/",
                "cancel_url": "http://localhost:8000/", "cus_name": "Test", "cus_email": "test@example.com",
                "cus_phone": "01700000000", "cus_add1": "Dhaka", "cus_city": "Dhaka", "cus_country": "Bangladesh",
                "shipping_method": "NO", "num_of_item": 1, "product_name": "Test", "product_category": "Test",
                "product_profile": "general",
            }
            try:
                body = requests.post(f"{sslcommerz._base()}/gwprocess/v4/api.php", data=data, timeout=25).json()
                if body.get("status") == "SUCCESS" and body.get("GatewayPageURL"):
                    self.ok(f"store '{cfg['STORE_ID']}' accepted — payment page created")
                else:
                    self.bad(body.get("failedreason") or str(body)[:200])
            except Exception as exc:  # noqa: BLE001
                self.bad(f"could not reach SSLCommerz: {exc}")

        self.stdout.write("Test card for SSLCommerz sandbox: choose any card/mobile option on the test page and follow its hints.")
