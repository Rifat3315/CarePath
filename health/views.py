from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render

from core.i18n import tr

from hospitals.referral import get_user_location, refer
from hospitals.views import location_context
from recommender.engine import diet_support_for_conditions
from recommender.models import RecommendationEvent
from recommender.tracking import log_impressions

from .body_areas import grouped
from .models import Condition, Symptom, SymptomCheck, Urgency
from .knowledge_bn import DISCLAIMER_BN
from .triage import DISCLAIMER, match_free_text, run_triage

POPULAR = ["fever", "cough", "headache", "sore-throat", "diarrhea", "vomiting", "heartburn", "fatigue",
           "joint-pain", "rash", "dizziness", "breathlessness", "abdominal-pain", "runny-nose"]


def checker(request):
    symptoms = list(Symptom.objects.all())
    popular = [s for s in symptoms if s.slug in POPULAR]
    if request.method == "POST":
        chosen = request.POST.getlist("symptoms")
        free_text = request.POST.get("free_text", "").strip()[:500]
        slugs = list(dict.fromkeys(chosen + match_free_text(free_text)))
        if not slugs:
            messages.warning(request, tr("Choose at least one symptom or describe how you feel."))
            return render(request, "health/checker.html", {"symptoms": symptoms, "popular": popular, "areas": grouped(symptoms),
                                                           "free_text": free_text})
        result = run_triage(slugs)
        check = SymptomCheck.objects.create(
            user=request.user if request.user.is_authenticated else None,
            free_text=free_text, top_condition=result.top_condition, confidence=result.confidence,
            urgency=result.urgency, specialty=result.specialty, red_flag_triggered=bool(result.red_flags),
            low_confidence=result.low_confidence, message=result.message, message_bn=result.message_bn,
            ranked=[[c.slug, round(p, 4)] for c, p in result.conditions],
        )
        check.symptoms.set(Symptom.objects.filter(slug__in=slugs))
        request.session.setdefault("my_checks", []).append(check.pk)
        request.session.modified = True
        return redirect(check)
    # ?s=fever&s=cough (from the home page) ticks those symptoms already
    return render(request, "health/checker.html", {"symptoms": symptoms, "popular": popular, "areas": grouped(symptoms),
                                                   "preselected": request.GET.getlist("s")})


def result(request, pk):
    check = get_object_or_404(SymptomCheck.objects.select_related("specialty", "top_condition"), pk=pk)
    # only the person who ran the check (same session or same user) can see it
    owner = (check.user_id and request.user.is_authenticated and check.user_id == request.user.id) or pk in request.session.get("my_checks", [])
    if not owner and not request.user.is_staff:
        messages.info(request, tr("That result is private. Run the symptom checker to get your own result."))
        return redirect("health:checker")

    by_slug = {c.slug: c for c in Condition.objects.filter(slug__in=[r[0] for r in check.ranked]).select_related("specialty").prefetch_related("helpful_tags", "avoid_tags")}
    ranked = [(by_slug[s], p, round(p * 100)) for i, (s, p) in enumerate(check.ranked) if s in by_slug and (i == 0 or p >= 0.05)]
    red_flags = check.symptoms.filter(is_red_flag=True) if check.red_flag_triggered else []

    diet_items, diet_conditions = [], []
    if check.urgency != Urgency.EMERGENCY and ranked:
        diet_conditions = [c for c, p, _ in ranked if p >= 0.2] or [ranked[0][0]]
        diet_items = diet_support_for_conditions(diet_conditions, request.user, limit=4)
        log_impressions(request, diet_items, RecommendationEvent.Source.CONDITION)

    hospital_query = f"?specialty={check.specialty.slug}" if check.specialty else ""
    if check.urgency == Urgency.EMERGENCY:
        hospital_query = "?emergency=1"
    loc = get_user_location(request)
    referral = refer(check.specialty, check.urgency, loc)
    return render(request, "health/result.html", {
        "referral": referral, "loc": loc, **location_context(),
        "check": check, "ranked": ranked, "red_flags": red_flags, "diet_items": diet_items,
        "diet_conditions": diet_conditions, "disclaimer": DISCLAIMER, "disclaimer_bn": DISCLAIMER_BN, "hospital_query": hospital_query,
        "symptoms": check.symptoms.all(),
    })
