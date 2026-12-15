"""Session-based shopping cart (works for guests and logged-in users)."""
from decimal import Decimal

from catalog.models import Product

SESSION_KEY = "cart"
MAX_QTY = 50


class Cart:
    def __init__(self, request):
        self.session = request.session
        self.data = self.session.setdefault(SESSION_KEY, {})

    def _save(self):
        self.session.modified = True

    def add(self, product, quantity=1, replace=False):
        key = str(product.pk)
        current = 0 if replace else self.data.get(key, 0)
        qty = max(0, min(MAX_QTY, current + int(quantity), product.stock))
        if qty <= 0:
            self.data.pop(key, None)
        else:
            self.data[key] = qty
        self._save()
        return qty

    def remove(self, product_id):
        self.data.pop(str(product_id), None)
        self._save()

    def clear(self):
        self.session[SESSION_KEY] = {}
        self.data = self.session[SESSION_KEY]
        self._save()

    def __len__(self):
        return sum(self.data.values())

    def lines(self):
        products = Product.objects.available().filter(pk__in=self.data.keys()).select_related("category")
        out = []
        for p in products:
            qty = self.data.get(str(p.pk), 0)
            out.append({"product": p, "quantity": qty, "line_total": p.price * qty})
        return out

    def product_ids(self):
        return [int(k) for k in self.data.keys()]

    def subtotal(self, lines=None):
        lines = lines if lines is not None else self.lines()
        return sum((line["line_total"] for line in lines), Decimal("0"))
