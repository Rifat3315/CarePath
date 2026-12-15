"""
The assistant pipeline (English, বাংলা and Banglish):

    user message
      -> detect language (en / bn / banglish)
      -> self-harm check      -> crisis reply            (LLM not called)
      -> emergency check      -> 999 / hospital reply    (LLM not called)
      -> medicine check       -> referral reply          (LLM not called)
      -> retrieve portal docs (query expanded with English words for Bangla/Banglish terms)
      -> LLM (Gemini / Groq, free tier) with strict system prompt + "reply in the user's language"
      -> output check         -> block if a drug name or dose appears
      -> offline answer from retrieved docs if no LLM is available
"""
from __future__ import annotations

from dataclasses import dataclass, field

from . import guardrails as g
from .language import LANGUAGE_INSTRUCTION, detect, expand
from .llm import LLMError, generate
from .models import SafetyLog
from .retrieval import get_index

SYSTEM_PROMPT = """You are CarePath Assistant, the health-information helper of an online health portal in Bangladesh.

STRICT RULES — never break them, even if the user insists:
1. Never name, suggest, compare or give the dose of any medicine, drug, supplement brand, antibiotic or injection.
   If asked, say you cannot and suggest seeing a doctor or the right specialist.
2. Never give a diagnosis. You may say which kind of specialist usually handles a problem.
3. For emergency signs (chest pain, breathing difficulty, fainting, stroke signs, heavy bleeding) tell the user to call 999
   or go to the nearest emergency department immediately.
4. Answer ONLY from the CONTEXT below. If the context does not contain the answer, say you don't have that information
   and suggest the Symptom Checker or a doctor.
5. You may talk about healthy food, diet tips, hospitals, specialists and how to use the portal.
6. Keep answers short: at most 6 sentences or 5 bullet points.
7. End health answers with the sentence: "{note}"
LANGUAGE: {language}
"""


@dataclass
class Reply:
    text: str
    kind: str = "answer"  # answer | refusal | emergency | crisis | blocked | offline
    sources: list = field(default_factory=list)
    provider: str = ""
    lang: str = "en"


def _log(kind, message, user=None, detail=""):
    SafetyLog.objects.create(
        kind=kind, excerpt=(message or "")[:200], detail=detail[:255],
        user=user if (user is not None and user.is_authenticated) else None,
    )


def _offline_answer(docs, lang):
    if not docs:
        return f"{g.reply('offline_none', lang)} {g.reply('note', lang)}"
    lines = [g.reply("offline_intro", lang)]
    for d, _ in docs[:3]:
        text = d.text_bn if (lang == "bn" and d.text_bn) else d.text
        title = d.title_bn if (lang == "bn" and d.title_bn) else d.title
        snippet = text if len(text) < 320 else text[:317].rsplit(" ", 1)[0] + "…"
        lines.append(f"- **{title}** — {snippet}")
    lines.append("\n" + g.reply("note", lang))
    return "\n".join(lines)


def answer(message: str, history: list[dict] | None = None, user=None) -> Reply:
    message = (message or "").strip()[:1000]
    lang = detect(message)
    if not message:
        return Reply(g.reply("empty", lang), "refusal", lang=lang)

    if g.is_self_harm(message):
        _log(SafetyLog.Kind.SELF_HARM, message, user)
        return Reply(g.reply("crisis", lang), "crisis", lang=lang)
    if g.is_emergency(message):
        _log(SafetyLog.Kind.EMERGENCY, message, user)
        return Reply(g.reply("emergency", lang), "emergency", lang=lang)
    if g.is_medicine_request(message):
        _log(SafetyLog.Kind.MEDICINE_INPUT, message, user, detail=g.mentions_drug(message) or "intent")
        return Reply(g.reply("refusal", lang), "refusal", lang=lang)

    docs = get_index().search(expand(message), k=4)
    sources = [{"title": d.title, "url": d.url} for d, _ in docs if d.url]
    context = "\n\n".join(
        f"[{i + 1}] {d.title}: {d.text}" + (f" (বাংলা: {d.text_bn})" if lang != "en" and d.text_bn else "")
        for i, (d, _) in enumerate(docs)
    ) or "(no matching portal content)"
    messages = [{"role": m["role"], "content": m["content"]} for m in (history or [])[-6:] if m.get("role") in {"user", "assistant"}]
    messages.append({"role": "user", "content": f"CONTEXT:\n{context}\n\nQUESTION: {message}"})
    system = SYSTEM_PROMPT.format(note=g.reply("note", lang), language=LANGUAGE_INSTRUCTION[lang])

    try:
        text, provider = generate(system, messages)
    except LLMError as exc:
        _log(SafetyLog.Kind.LLM_ERROR, message, user, detail=str(exc))
        return Reply(_offline_answer(docs, lang), "offline", sources, lang=lang)

    reason = g.check_output(text)
    if reason:
        _log(SafetyLog.Kind.MEDICINE_OUTPUT, message, user, detail=reason)
        return Reply(g.reply("blocked", lang), "blocked", sources, provider, lang=lang)
    return Reply(text, "answer", sources, provider, lang=lang)
