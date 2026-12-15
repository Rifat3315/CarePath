from decimal import Decimal

from accounts.models import HealthProfile, User
from catalog.models import Category, Product
from core.tests.base import PortalTestCase
from health.models import Allergen, Condition
from orders.models import Order, OrderItem
from recommender import engine


class RecommenderSafetyTest(PortalTestCase):
    def setUp(self):
        med = Category.objects.create(slug="medicine", name="Medicine", is_medicine=True)
        self.medicine = Product.objects.create(category=med, name="Test Tablet", slug="test-tablet", description="vitamin c low sugar iron",
                                               price=Decimal("10"), stock=100)
        self.user = User.objects.create_user("r@test.com", "Pass-word-123", full_name="R")
        hp = HealthProfile.objects.create(user=self.user, consent=True)
        hp.conditions.set([Condition.objects.get(slug="diabetes")])
        hp.allergies.set([Allergen.objects.get(slug="nuts")])
        order = Order.objects.create(user=self.user, full_name="R", phone="01700000000", address="x", status="delivered")
        for slug in ["guava-peyara", "red-rice-lal-chal", "almonds"]:
            p = Product.objects.get(slug=slug)
            OrderItem.objects.create(order=order, product=p, product_name=p.name, unit_price=p.price, quantity=1)

    def all_recs(self):
        recs = engine.recommend_for_user(self.user, limit=50)
        recs += engine.similar_products(Product.objects.get(slug="guava-peyara"), self.user, limit=50)
        recs += engine.diet_support_for_conditions(list(Condition.objects.all()), self.user, limit=50)
        recs += engine.recommend_for_user(None, limit=50)
        return recs

    def test_medicine_is_never_recommended(self):
        self.assertTrue(self.all_recs())
        self.assertNotIn(self.medicine, self.all_recs())
        self.assertFalse(Product.objects.available().filter(category__is_medicine=True).exists())

    def test_allergens_and_avoid_tags_filtered(self):
        for p in engine.recommend_for_user(self.user, limit=50):
            self.assertFalse(p.allergens.filter(slug="nuts").exists(), p)
            self.assertFalse(p.tags.filter(slug="high-sugar").exists(), p)  # diabetes avoids high sugar

    def test_condition_support_matches_helpful_tags(self):
        diabetes = Condition.objects.get(slug="diabetes")
        recs = engine.diet_support_for_conditions([diabetes], None, limit=6)
        helpful = set(diabetes.helpful_tags.values_list("slug", flat=True))
        self.assertTrue(recs)
        for p in recs:
            self.assertTrue(helpful & set(p.tags.values_list("slug", flat=True)))

    def test_out_of_stock_not_recommended(self):
        Product.objects.filter(slug="apple").update(stock=0)
        self.assertNotIn(Product.objects.get(slug="apple"), self.all_recs())
