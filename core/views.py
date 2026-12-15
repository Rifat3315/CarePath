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
            ("checker", reverse("health:checker"), "Symptom checker",
             "Find out how urgent it is and which specialist to see."),
            ("hospital-2", reverse("hospitals:list"), "Nearest hospitals",
             "309 Dhaka hospitals, sorted by distance from your area."),
            ("market", reverse("catalog:list"), "Healthy shop",
             "Fresh food and health devices. No medicines."),
            ("phone", reverse("chatbot:chat"), "Health assistant",
             "Ask about food, doctors or hospitals in English or Bangla."),
        ],
        "categories": Category.objects.filter(is_medicine=False),
        "n_products": Product.objects.available().count(),
        "n_hospitals": Hospital.objects.filter(is_active=True).count(),
        "n_specialties": Specialty.objects.exclude(slug="emergency").count(),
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
