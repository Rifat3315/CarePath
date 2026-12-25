from django.urls import reverse

from core.tests.base import PortalTestCase


class ShopAddToCartTest(PortalTestCase):
    def test_add_buttons_are_not_inside_the_filter_form(self):
        """Nested forms break 'Add to cart' (the browser sends the filter form instead)."""
        import re
        html = self.client.get(reverse("catalog:list")).content.decode()
        filters = html[html.index('id="filters"'):]
        filters = filters[:filters.index("</form>")]
        self.assertNotIn("cart/add", filters)
        self.assertTrue(re.search(r'action="/orders/cart/add/\d+/"', html))
