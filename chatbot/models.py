from django.conf import settings
from django.db import models


class KnowledgeArticle(models.Model):
    """Verified content the assistant is allowed to answer from (RAG knowledge base)."""

    title = models.CharField(max_length=200)
    body = models.TextField()
    topic = models.CharField(max_length=60, blank=True, help_text="e.g. diet, specialist, portal, emergency")
    is_published = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["title"]

    def __str__(self):
        return self.title


class SafetyLog(models.Model):
    """Every time a guardrail fires. Lets admins and examiners audit the safety layer."""

    class Kind(models.TextChoices):
        MEDICINE_INPUT = "medicine_input", "Medicine question refused"
        MEDICINE_OUTPUT = "medicine_output", "LLM answer blocked (medicine found)"
        EMERGENCY = "emergency", "Emergency alert shown"
        SELF_HARM = "self_harm", "Crisis support shown"
        LLM_ERROR = "llm_error", "LLM unavailable (offline answer)"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    kind = models.CharField(max_length=20, choices=Kind.choices)
    excerpt = models.CharField(max_length=200, blank=True, help_text="First 200 characters of the message.")
    detail = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.get_kind_display()} @ {self.created_at:%Y-%m-%d %H:%M}"
