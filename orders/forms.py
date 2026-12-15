from django import forms

from .models import Order
from . import sslcommerz
from core.i18n import tr, tr_lazy


class CheckoutForm(forms.ModelForm):
    class Meta:
        model = Order
        fields = ["full_name", "phone", "address", "note", "payment_method"]
        widgets = {
            "address": forms.Textarea(attrs={"rows": 3, "placeholder": tr_lazy("House, road, area")}),
            "note": forms.TextInput(attrs={"placeholder": tr_lazy("Optional delivery note")}),
            "payment_method": forms.RadioSelect,
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        choices = [(Order.PaymentMethod.COD, tr("Cash on delivery"))]
        if sslcommerz.is_configured():
            choices.append((Order.PaymentMethod.SSLCOMMERZ, tr("Card or mobile banking (SSLCommerz, test mode)")))
        self.fields["payment_method"].choices = choices
        self.fields["payment_method"].initial = Order.PaymentMethod.COD

    def clean_phone(self):
        phone = "".join(ch for ch in self.cleaned_data["phone"] if ch.isdigit() or ch == "+")
        if len(phone.lstrip("+")) < 10:
            raise forms.ValidationError(tr("Enter a valid phone number."))
        return phone
