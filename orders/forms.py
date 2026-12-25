from django import forms

from .models import Order
from . import aamarpay, bkash, sslcommerz
from core.i18n import tr, tr_lazy


class CheckoutForm(forms.ModelForm):
    class Meta:
        model = Order
        fields = ["full_name", "phone", "address", "note", "payment_method"]
        widgets = {
            "address": forms.Textarea(attrs={"rows": 3, "placeholder": tr_lazy("House, road, area")}),
            "note": forms.TextInput(attrs={"placeholder": tr_lazy("Optional delivery note")}),
            "payment_method": forms.Select,
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Cash on delivery + SSLCommerz sandbox. Optional gateways appear only when switched on in .env.
        choices = [(Order.PaymentMethod.COD, tr("Cash on delivery"))]
        if sslcommerz.is_configured():
            choices.append((Order.PaymentMethod.SSLCOMMERZ, tr("SSLCommerz: card, bKash, Nagad or Rocket (test mode)")))
        if aamarpay.is_configured():
            choices.append((Order.PaymentMethod.AAMARPAY, tr("aamarPay: card, bKash, Nagad or Rocket (test mode)")))
        if bkash.is_configured():
            choices.append((Order.PaymentMethod.BKASH, tr("bKash wallet (test mode)")))
        if not (sslcommerz.is_configured() or aamarpay.is_configured()):
            # no online gateway switched on: the built-in demo payment keeps the online flow working offline
            choices.append((Order.PaymentMethod.DEMO, tr("Card, bKash or Nagad (demo payment)")))
        self.fields["payment_method"].choices = choices
        self.fields["payment_method"].initial = Order.PaymentMethod.COD

    def clean_phone(self):
        phone = "".join(ch for ch in self.cleaned_data["phone"] if ch.isdigit() or ch == "+")
        if len(phone.lstrip("+")) < 10:
            raise forms.ValidationError(tr("Enter a valid phone number."))
        return phone
