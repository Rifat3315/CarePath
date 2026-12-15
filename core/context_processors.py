from django.conf import settings


def site(request):
    return {
        "SITE_NAME": "CarePath",
        "SITE_TAGLINE": "AI-assisted health portal — diet support & doctor referral",
        "EMERGENCY_NUMBER": "999",
        "LLM_ENABLED": bool(settings.LLM.get("GEMINI_API_KEY") or settings.LLM.get("GROQ_API_KEY")),
    }
