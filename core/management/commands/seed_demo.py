from io import StringIO
"""
python manage.py seed_demo            # taxonomy + products + hospitals + articles + demo users/orders
python manage.py seed_demo --no-demo-users   # only reference data (for production)
python manage.py seed_demo --reset    # delete demo users/orders first
"""
import csv
import tempfile
import os
import random
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify

from accounts.models import HealthProfile, User
from hospitals.management.commands.import_facilities import facility_type_from
from catalog.models import Category, Product, Review
from chatbot.models import KnowledgeArticle
from core import seed_data as sd
from health import knowledge as kb
from health import knowledge_bn as kbn
from health.models import Allergen, Condition, DietTag, Specialty, Symptom, SymptomCheck
from hospitals.models import Hospital
from orders.models import Order, OrderEvent, OrderItem

DEMO_DOMAIN = "demo.carepath.local"


DEMO_DISTRICTS = ["Dhaka"] * 6 + ["Gazipur", "Narayanganj", "Chattogram", "Chattogram", "Sylhet", "Rajshahi",
                                  "Khulna", "Bogura", "Cumilla", "Mymensingh", "Rangpur", "Barishal"]
DEMO_SYMPTOM_SETS = [
    ["fever", "headache", "pain-behind-eyes", "body-ache"], ["fever", "cough", "sore-throat"], ["runny-nose", "sneezing", "sore-throat"],
    ["diarrhea", "vomiting", "abdominal-cramps"], ["burning-stomach-pain", "heartburn", "bloating"], ["joint-pain", "joint-stiffness", "morning-stiffness"],
    ["rash", "itching", "red-patches"], ["excessive-thirst", "frequent-urination", "fatigue"], ["burning-urination", "frequent-urination", "lower-abdominal-pain"],
    ["chest-pain", "pain-arm-jaw", "sweating"], ["headache", "one-sided-headache", "sensitivity-light"], ["back-pain", "neck-pain"],
    ["cough-with-phlegm", "fever", "breathlessness"], ["pimples", "oily-skin", "blackheads"], ["low-mood", "insomnia", "fatigue"],
    ["face-drooping", "one-side-weakness", "slurred-speech"], ["fever", "yellow-eyes-skin", "dark-urine"],
]


class Command(BaseCommand):
    help = "Load reference data (symptoms, conditions, specialists, products, hospitals, articles) and demo users/orders."

    def add_arguments(self, parser):
        parser.add_argument("--no-demo-users", action="store_true", help="Skip demo customers, orders and reviews.")
        parser.add_argument("--reset", action="store_true", help="Delete existing demo customers and their orders first.")
        parser.add_argument("--customers", type=int, default=30)
        parser.add_argument("--seed", type=int, default=7)

    @transaction.atomic
    def handle(self, *args, **opts):
        self.rng = random.Random(opts["seed"])
        self.load_taxonomy()
        self.load_catalog()
        self.load_hospitals()
        self.load_articles()
        self.ensure_admin()
        if not opts["no_demo_users"]:
            if opts["reset"]:
                demo = User.objects.filter(email__endswith=DEMO_DOMAIN)
                Order.objects.filter(user__in=demo).delete()
                demo.delete()
            self.load_demo_customers(opts["customers"])
            self.load_demo_checks()
        self.stdout.write(self.style.SUCCESS("Demo data ready."))

    # ------------------------------------------------------------------
    def load_taxonomy(self):
        for slug, name, desc in kb.SPECIALTIES:
            Specialty.objects.update_or_create(slug=slug, defaults={"name": name, "description": desc,
                                                                    "name_bn": kbn.SPECIALTY_BN.get(slug, ""),
                                                                    "description_bn": kbn.SPECIALTY_DESC_BN.get(slug, "")})
        for slug, name in kb.DIET_TAGS:
            DietTag.objects.update_or_create(slug=slug, defaults={"name": name, "name_bn": kbn.DIET_TAG_BN.get(slug, "")})
        for slug, name in kb.ALLERGENS:
            Allergen.objects.update_or_create(slug=slug, defaults={"name": name})
        for slug, name, bn, red, kw in kb.SYMPTOMS:
            Symptom.objects.update_or_create(slug=slug, defaults={"name": name, "name_bn": bn, "is_red_flag": red, "keywords": kw})
        tags = {t.slug: t for t in DietTag.objects.all()}
        syms = {s.slug: s for s in Symptom.objects.all()}
        for c in kb.CONDITIONS:
            obj, _ = Condition.objects.update_or_create(slug=c["slug"], defaults={
                "name": c["name"], "group": c["group"], "description": c["description"],
                "specialty": Specialty.objects.get(slug=c["specialty"]), "urgency": c["urgency"],
                "self_care": c["self_care"], "selectable_in_profile": c["slug"] in kb.PROFILE_CONDITIONS,
                "name_bn": kbn.CONDITION_BN.get(c["slug"], ("", ""))[0], "self_care_bn": kbn.CONDITION_BN.get(c["slug"], ("", ""))[1],
                "description_bn": kbn.CONDITION_DESC_BN.get(c["slug"], ""),
            })
            obj.symptoms.set([syms[s] for s in c["symptoms"]])
            obj.helpful_tags.set([tags[t] for t in c["helpful"]])
            obj.avoid_tags.set([tags[t] for t in c["avoid"]])
        self.stdout.write(f"  {Symptom.objects.count()} symptoms, {Condition.objects.count()} conditions, {Specialty.objects.count()} specialties")

    def load_catalog(self):
        for i, (slug, name, icon, desc) in enumerate(sd.CATEGORIES):
            name_bn, desc_bn = kbn.CATEGORY_BN.get(slug, ("", ""))
            Category.objects.update_or_create(slug=slug, defaults={"name": name, "icon": icon, "description": desc, "ordering": i,
                                                                   "name_bn": name_bn, "description_bn": desc_bn})
        tags = {t.slug: t for t in DietTag.objects.all()}
        allergens = {a.slug: a for a in Allergen.objects.all()}
        for name, cat, price, unit, stock, emoji, ptags, pall, veg, note, desc in sd.PRODUCTS:
            p, created = Product.objects.update_or_create(slug=slugify(name), defaults={
                "name": name, "category": Category.objects.get(slug=cat), "price": Decimal(price), "unit": unit,
                "emoji": emoji, "is_vegetarian": veg, "nutrition_note": note, "description": desc, "is_active": True,
                "name_bn": kbn.PRODUCT_BN.get(name, ""),
                "nutrition_note_bn": kbn.PRODUCT_TEXT_BN.get(name, ("", ""))[0],
                "description_bn": kbn.PRODUCT_TEXT_BN.get(name, ("", ""))[1],
            })
            if created:
                p.stock = stock
                p.save(update_fields=["stock"])
            p.tags.set([tags[t] for t in ptags])
            p.allergens.set([allergens[a] for a in pall])
        self.stdout.write(f"  {Product.objects.count()} products in {Category.objects.count()} categories")

    def load_hospitals(self):
        """Dhaka: real hospitals from data/dhaka_hospitals.csv (OpenStreetMap, see data/README.md).
        Rest of Bangladesh: OpenStreetMap health facilities from data/bangladesh_hospitals.csv,
        plus data/facilities_sample.csv for any district hospital / medical college missing from the map.
        More can be added with: python manage.py import_facilities <file.csv>"""
        path = settings.BASE_DIR / "data" / "dhaka_hospitals.csv"
        specialties = {s.slug: s for s in Specialty.objects.all()}
        keep = []
        with open(path, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                slug = slugify(row["name"])[:110] or "hospital"
                base, n = slug, 2
                while slug in keep:                       # two hospitals with the same name
                    slug, n = f"{base}-{n}", n + 1
                keep.append(slug)
                h, _ = Hospital.objects.update_or_create(slug=slug, defaults={
                    "name": row["name"], "facility_type": row["facility_type"] or Hospital.FacilityType.PRIVATE,
                    "division": "Dhaka", "district": "Dhaka", "area": row["upazila"], "upazila": row["upazila"],
                    "address": row["address"] or row["upazila"], "phone": row["phone"],
                    "latitude": float(row["latitude"]) if row["latitude"] else None,
                    "longitude": float(row["longitude"]) if row["longitude"] else None,
                    "has_emergency": row["emergency"].strip().lower() == "yes", "website": row["website"],
                    "source": "OpenStreetMap contributors (ODbL)", "is_demo": False, "is_active": True,
                })
                slugs = [x.strip() for x in row["specialties"].split(";") if x.strip() and x.strip() != "-"]
                if h.has_emergency:
                    slugs.append("emergency")
                h.specialties.set([specialties[x] for x in slugs if x in specialties])
        # Dhaka list is the source of truth for Dhaka-city OSM hospitals
        Hospital.objects.filter(source="OpenStreetMap contributors (ODbL)", district="Dhaka").exclude(slug__in=keep).delete()

        # Rest of Bangladesh: OpenStreetMap health facilities (built by data/build_bangladesh_csv.py)
        osm = settings.BASE_DIR / "data" / "bangladesh_hospitals.csv"
        Hospital.objects.filter(source="OpenStreetMap contributors (ODbL)").exclude(district="Dhaka").delete()  # reload cleanly
        call_command("import_facilities", str(osm), "--real", source="OpenStreetMap contributors (ODbL)", stdout=StringIO())
        # Fill gaps from the sample list: a district hospital / medical college where the map has none
        Hospital.objects.filter(source__startswith="Sample").delete()   # re-added below only where still needed
        have = set(Hospital.objects.filter(facility_type__in=["district", "medical_college"]).values_list("district", "facility_type"))
        sample = settings.BASE_DIR / "data" / "facilities_sample.csv"
        with open(sample, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            rows = [r for r in reader if r["district"] != "Dhaka"
                    and (r["district"], facility_type_from(r["facility_type"])) not in have]
            fieldnames = reader.fieldnames
        if rows:
            with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, newline="", encoding="utf-8") as tmp:
                w = csv.DictWriter(tmp, fieldnames=fieldnames)
                w.writeheader()
                w.writerows(rows)
            call_command("import_facilities", tmp.name, source="Sample (verify with DGHS)", stdout=StringIO())
            os.unlink(tmp.name)
        Hospital.objects.filter(district="Dhaka", source__startswith="Sample").delete()
        districts = Hospital.objects.values("district").distinct().count()
        self.stdout.write(f"  {Hospital.objects.count()} hospitals in {districts} districts")

    def load_articles(self):
        for title, topic, body in sd.ARTICLES:
            KnowledgeArticle.objects.update_or_create(title=title, defaults={"topic": topic, "body": body, "is_published": True})
        self.stdout.write(f"  {KnowledgeArticle.objects.count()} knowledge articles")

    def ensure_admin(self):
        if User.objects.filter(is_superuser=True).exists():
            return
        email = os.environ.get("ADMIN_EMAIL", "admin@carepath.local")
        password = os.environ.get("ADMIN_PASSWORD")
        if not password and not settings.DEBUG:
            self.stdout.write(self.style.WARNING("  No admin created. Set ADMIN_EMAIL/ADMIN_PASSWORD or run: python manage.py createsuperuser"))
            return
        User.objects.create_superuser(email, password or "Admin@12345", full_name="CarePath Admin")
        shown = "(password from ADMIN_PASSWORD)" if password else "/ Admin@12345 (change this password!)"
        self.stdout.write(self.style.WARNING(f"  Created admin: {email} {shown}"))

    # ------------------------------------------------------------------
    def load_demo_checks(self, n=140):
        """Symptom checks over the last 30 days, so the dashboard has something to show."""
        from health.triage import run_triage
        if SymptomCheck.objects.count() >= n:
            return
        rng, now = self.rng, timezone.now()
        users = list(User.objects.filter(email__endswith=DEMO_DOMAIN)) + [None] * 10
        for _ in range(n):
            slugs = rng.choice(DEMO_SYMPTOM_SETS)
            result = run_triage(slugs)
            check = SymptomCheck.objects.create(
                user=rng.choice(users), top_condition=result.top_condition, confidence=result.confidence,
                urgency=result.urgency, specialty=result.specialty, red_flag_triggered=bool(result.red_flags),
                low_confidence=result.low_confidence, message=result.message, message_bn=result.message_bn,
                ranked=[[c.slug, round(p, 4)] for c, p in result.conditions])
            check.symptoms.set(Symptom.objects.filter(slug__in=slugs))
            when = now - timedelta(days=rng.randint(0, 29), hours=rng.randint(0, 23))
            SymptomCheck.objects.filter(pk=check.pk).update(created_at=when)
        self.stdout.write(f"  {n} demo symptom checks")

    def load_demo_customers(self, n):
        rng = self.rng
        products = list(Product.objects.available().prefetch_related("tags", "allergens"))
        by_tag = {}
        for p in products:
            for t in p.tags.all():
                by_tag.setdefault(t.slug, []).append(p)
        now = timezone.now()
        created_orders = 0

        demo_user = None
        for i in range(n):
            persona = sd.PERSONAS[i % len(sd.PERSONAS)]
            pname, ptags, pconds, pallergies, veg = persona
            first, last = sd.FIRST_NAMES[i % len(sd.FIRST_NAMES)], rng.choice(sd.LAST_NAMES)
            email = f"{first.lower()}.{pname}{i}@{DEMO_DOMAIN}"
            user, created = User.objects.get_or_create(email=email, defaults={"full_name": f"{first} {last}", "phone": "", "address": "Dhaka"})
            if created:
                user.set_password("Demo@12345")
                user.date_joined = now - timedelta(days=rng.randint(30, 120))
                user.save()
            if not user.district:  # where demo customers live (mostly Dhaka)
                user.district = rng.choice(DEMO_DISTRICTS)
                user.area = rng.choice(["Uttara", "Mirpur", "Dhanmondi", "Mohammadpur", "Badda"]) if user.district == "Dhaka" else ""
                user.save(update_fields=["district", "area"])
            if i == 0:
                demo_user = user
            hp, _ = HealthProfile.objects.get_or_create(user=user)
            hp.consent = bool(pconds or pallergies)
            hp.diet_preference = "vegetarian" if veg else "any"
            hp.age_group = rng.choice(["adult", "adult", "senior"])
            hp.save()
            hp.conditions.set(Condition.objects.filter(slug__in=pconds))
            hp.allergies.set(Allergen.objects.filter(slug__in=pallergies))
            if not created:
                continue

            pool = [p for t in ptags for p in by_tag.get(t, [])]
            pool = [p for p in pool if not ({a.slug for a in p.allergens.all()} & set(pallergies)) and (p.is_vegetarian or not veg)]
            for k in range(rng.randint(2, 5)):
                basket = set(rng.sample(pool, min(len(pool), rng.randint(2, 4))))
                if rng.random() < 0.3:
                    basket.add(rng.choice(products))
                when = now - timedelta(days=rng.randint(0, 45), hours=rng.randint(0, 23))
                status = rng.choices(["delivered", "shipped", "confirmed", "pending", "cancelled"], [60, 10, 10, 12, 8])[0]
                order = Order.objects.create(
                    user=user, full_name=user.full_name, phone="01000000000", address="House 1, Road 1, Dhaka",
                    status=status, payment_method=rng.choice(["cod", "cod", "aamarpay", "bkash"]),
                    payment_status="paid" if status == "delivered" else "unpaid", delivery_fee=Decimal("60"),
                )
                for p in basket:
                    OrderItem.objects.create(order=order, product=p, product_name=p.name, unit_price=p.price, quantity=rng.randint(1, 3))
                order.recalculate()
                Order.objects.filter(pk=order.pk).update(created_at=when, updated_at=when)
                OrderEvent.objects.create(order=order, from_status="pending", to_status=status, note="Demo data")
                created_orders += 1
                if status == "delivered":
                    for p in basket:
                        if rng.random() < 0.5:
                            Review.objects.update_or_create(product=p, user=user, defaults={
                                "rating": rng.choices([5, 4, 3, 2], [45, 35, 15, 5])[0],
                                "comment": rng.choice(["Fresh and good quality.", "Delivered on time.", "Good value.", "", "Will buy again."]),
                            })
        self.stdout.write(f"  {n} demo customers (password Demo@12345), {created_orders} new demo orders")
        if demo_user:
            self.stdout.write(f"  Example login: {demo_user.email} / Demo@12345")
