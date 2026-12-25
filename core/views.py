import json

from django.conf import settings
from django.urls import reverse
from django.shortcuts import render

from catalog.models import Category, Product
from health.models import Specialty
from hospitals.models import Hospital
from recommender.engine import recommend_for_user
from recommender.models import RecommendationEvent
from recommender.tracking import log_impressions


def home(request):
    for_you = recommend_for_user(request.user, limit=4)
    log_impressions(request, for_you, RecommendationEvent.Source.FOR_YOU if request.user.is_authenticated else RecommendationEvent.Source.POPULAR)
    return render(request, "core/home.html", {
        "for_you": for_you,
        "services": [
            ("checker", reverse("health:checker"), "Symptom checker", "Open the symptom checker", [
                "Tick your symptoms or type them in Bangla, English or Banglish",
                "See if it is an emergency, needs a doctor soon, or is mild",
                "Find out which specialist to see",
            ]),
            ("hospital-2", reverse("hospitals:list"), "Nearest hospitals", "Find a hospital", [
                "Hospitals in all 64 districts, nearest first",
                "Filter by specialist, district or emergency department",
                "Phone number, address and map for each hospital",
            ]),
            ("market", reverse("catalog:list"), "Healthy shop", "Browse the shop", [
                "Fresh food and health devices, no medicines",
                "Foods that clash with your allergies are flagged",
                "Cash on delivery or online payment (test mode)",
            ]),
            ("phone", reverse("chatbot:chat"), "Health assistant", "Ask the assistant", [
                "Ask about food, doctors or hospitals",
                "Answers in the language you write in",
                "Refuses medicine questions and points to a doctor",
            ]),
        ],
        "categories": Category.objects.filter(is_medicine=False),
        "n_products": Product.objects.available().count(),
        "n_hospitals": Hospital.objects.filter(is_active=True).count(),
        "n_specialties": Specialty.objects.exclude(slug="emergency").count(),
        **_example(),
        "emergency_hospitals": Hospital.objects.filter(is_active=True, has_emergency=True)[:3],
    })


def about(request):
    meta = {}
    path = settings.ML_MODEL_DIR / "triage_model.json"
    if path.exists():
        meta = json.loads(path.read_text())
    return render(request, "core/about.html", {"meta": meta})


def safety(request):
    return render(request, "core/safety.html")


def not_found(request, exception=None):
    return render(request, "core/404.html", status=404)


HERO_SYMPTOMS = ["fever", "cough", "headache", "abdominal-pain", "rash", "joint-pain", "chest-pain"]


def _example():
    """Symptom chips for the home page and a real example of what a result looks like."""
    from health.models import Symptom
    symptoms = {s.slug: s for s in Symptom.objects.filter(slug__in=HERO_SYMPTOMS + ["fever", "joint-pain", "headache"])}
    hospital = (Hospital.objects.filter(is_active=True, name__icontains="Dhaka Medical College").first()
                or Hospital.objects.filter(is_active=True, facility_type="medical_college").first())
    return {
        "hero_symptoms": [symptoms[s] for s in HERO_SYMPTOMS if s in symptoms],
        "example_symptoms": [symptoms[s] for s in ["fever", "joint-pain", "headache"] if s in symptoms],
        "example_specialty": Specialty.objects.filter(slug="general-medicine").first(),
        "example_hospital": hospital,
    }


def photo_credits(request):
    """Who took the product photos (Wikimedia Commons licences ask for this)."""
    import json

    from .photos import PRODUCT_DIR
    f = PRODUCT_DIR / "credits.json"
    credits = sorted(json.loads(f.read_text(encoding="utf-8")).values(), key=lambda c: c["product"]) if f.exists() else []
    return render(request, "core/photo_credits.html", {"credits": credits})
