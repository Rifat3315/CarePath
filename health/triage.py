"""
Triage service: symptoms -> urgency + specialist referral (+ diet tips).

Order of decisions (safety first):
  1. Red-flag rule layer: any red-flag symptom => EMERGENCY, whatever the model says.
  2. ML model ranks likely condition groups.
  3. Low confidence => refer to a general physician instead of guessing.
  4. Urgency = the most serious urgency among reasonably likely conditions.

Never returns a medicine.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from django.conf import settings

from . import ml
from .models import URGENCY_RANK, Condition, Specialty, Symptom, Urgency

LOW_CONFIDENCE = 0.40       # below this, we don't name a condition with confidence
CONSIDER_THRESHOLD = 0.20   # conditions above this affect the urgency level

DISCLAIMER = (
    "This is not a diagnosis. It is a guide to help you decide how soon to see a doctor and which "
    "specialist to see. Only a doctor can diagnose and prescribe treatment."
)


@dataclass
class TriageResult:
    urgency: str
    specialty: Specialty | None
    conditions: list = field(default_factory=list)  # [(Condition, probability)]
    red_flags: list = field(default_factory=list)   # [Symptom]
    low_confidence: bool = False
    model_available: bool = True
    message: str = ""
    message_bn: str = ""

    @property
    def top_condition(self):
        return self.conditions[0][0] if self.conditions else None

    @property
    def confidence(self):
        return self.conditions[0][1] if self.conditions else 0.0


def match_free_text(text: str) -> list[str]:
    """Map free text (English / Banglish / Bangla) to symptom slugs using keyword lists."""
    if not text:
        return []
    t = " " + re.sub(r"\s+", " ", text.lower()) + " "
    found = []
    # longer keywords first so "severe breathing difficulty" wins over "breathing"
    pairs = []
    for s in Symptom.objects.all():
        for kw in s.keyword_list() + [s.name.lower()]:
            if len(kw) >= 3:
                pairs.append((kw, s.slug))
    pairs.sort(key=lambda p: -len(p[0]))
    for kw, slug in pairs:
        if kw in t and slug not in found:
            found.append(slug)
            t = t.replace(kw, " ")
    return found


def run_triage(symptom_slugs: list[str]) -> TriageResult:
    symptoms = list(Symptom.objects.filter(slug__in=symptom_slugs))
    red_flags = [s for s in symptoms if s.is_red_flag]
    emergency = Specialty.objects.filter(slug="emergency").first()
    general = Specialty.objects.filter(slug="general-medicine").first()

    bundle = ml.load_model(settings.ML_MODEL_DIR)
    ranked = ml.predict_proba(bundle, [s.slug for s in symptoms]) if bundle else []
    by_slug = {c.slug: c for c in Condition.objects.filter(slug__in=[r[0] for r in ranked]).select_related("specialty")}
    conditions = [(by_slug[slug], p) for slug, p in ranked if slug in by_slug]

    # 1. red-flag override
    if red_flags:
        return TriageResult(
            urgency=Urgency.EMERGENCY, specialty=emergency, conditions=conditions, red_flags=red_flags,
            model_available=bool(bundle),
            message="One or more of your symptoms can be a sign of a medical emergency. Call 999 or go to the nearest emergency department now.",
            message_bn="আপনার এক বা একাধিক লক্ষণ জরুরি অবস্থার ইঙ্গিত হতে পারে। এখনই ৯৯৯-এ কল করুন বা নিকটস্থ জরুরি বিভাগে যান।",
        )

    if not conditions:
        return TriageResult(
            urgency=Urgency.DOCTOR, specialty=general, model_available=bool(bundle), low_confidence=True,
            message="We could not match these symptoms. Please see a general physician (Medicine specialist).",
            message_bn="লক্ষণগুলো মেলানো যায়নি। অনুগ্রহ করে একজন মেডিসিন বিশেষজ্ঞ দেখান।",
        )

    top, top_p = conditions[0]
    considered = [c for c, p in conditions if p >= CONSIDER_THRESHOLD] or [top]
    urgency = max((c.urgency for c in considered), key=lambda u: URGENCY_RANK[u])

    if top_p < LOW_CONFIDENCE:
        # Several possibilities: start with a general physician.
        return TriageResult(
            urgency=urgency if urgency != Urgency.MILD else Urgency.DOCTOR, specialty=general,
            conditions=conditions, low_confidence=True,
            message="Your symptoms match several possible conditions. A general physician (Medicine specialist) is the best first step.",
            message_bn="আপনার লক্ষণ কয়েকটি রোগের সাথে মেলে। প্রথমে একজন মেডিসিন বিশেষজ্ঞ দেখানোই ভালো।",
        )

    specialty = emergency if urgency == Urgency.EMERGENCY else top.specialty
    msg = {
        Urgency.EMERGENCY: "These symptoms may be serious. Call 999 or go to the nearest emergency department now.",
        Urgency.DOCTOR: f"Please book an appointment with a {top.specialty.name} soon.",
        Urgency.MILD: "This is usually mild. Rest and self-care often help; see a doctor if it gets worse or does not improve.",
    }[urgency]
    msg_bn = {
        Urgency.EMERGENCY: "লক্ষণগুলো গুরুতর হতে পারে। এখনই ৯৯৯-এ কল করুন বা নিকটস্থ জরুরি বিভাগে যান।",
        Urgency.DOCTOR: f"শীঘ্রই একজন {top.specialty.name_bn or 'বিশেষজ্ঞ'} দেখান।",
        Urgency.MILD: "সাধারণত এটি হালকা। বিশ্রাম ও ঘরোয়া যত্নে উপকার হয়; না কমলে বা বাড়লে ডাক্তার দেখান।",
    }[urgency]
    return TriageResult(urgency=urgency, specialty=specialty, conditions=conditions, message=msg, message_bn=msg_bn)
