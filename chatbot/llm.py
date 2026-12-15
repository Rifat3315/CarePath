"""
Thin, provider-agnostic wrapper around FREE LLM APIs.

  * Google Gemini (free tier, AI Studio key)   LLM_PROVIDER=gemini
  * Groq (free tier, OpenAI-compatible)          LLM_PROVIDER=groq

If the chosen provider fails, the other one is tried; if both fail (or no key
is set) the caller falls back to an offline answer built from retrieved text.
Only the user's question and retrieved portal text are sent — never their
name, email, phone or address.
"""
from __future__ import annotations

import logging

import requests
from django.conf import settings

log = logging.getLogger(__name__)


class LLMError(Exception):
    pass


def _gemini(system: str, messages: list[dict]) -> str:
    cfg = settings.LLM
    if not cfg["GEMINI_API_KEY"]:
        raise LLMError("no Gemini key")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{cfg['GEMINI_MODEL']}:generateContent"
    contents = [{"role": "model" if m["role"] == "assistant" else "user", "parts": [{"text": m["content"]}]} for m in messages]
    body = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": contents,
        "generationConfig": {"temperature": 0.3, "maxOutputTokens": 600},
    }
    r = requests.post(url, json=body, headers={"x-goog-api-key": cfg["GEMINI_API_KEY"]}, timeout=cfg["TIMEOUT"])
    if r.status_code != 200:
        raise LLMError(f"Gemini HTTP {r.status_code}: {r.text[:200]}")
    data = r.json()
    try:
        return "".join(p.get("text", "") for p in data["candidates"][0]["content"]["parts"]).strip()
    except (KeyError, IndexError) as exc:
        raise LLMError(f"Gemini returned no text: {str(data)[:200]}") from exc


def _groq(system: str, messages: list[dict]) -> str:
    cfg = settings.LLM
    if not cfg["GROQ_API_KEY"]:
        raise LLMError("no Groq key")
    r = requests.post(
        "https://api.groq.com/openai/v1/chat/completions",
        json={"model": cfg["GROQ_MODEL"], "temperature": 0.3, "max_tokens": 600,
              "messages": [{"role": "system", "content": system}] + messages},
        headers={"Authorization": f"Bearer {cfg['GROQ_API_KEY']}"},
        timeout=cfg["TIMEOUT"],
    )
    if r.status_code != 200:
        raise LLMError(f"Groq HTTP {r.status_code}: {r.text[:200]}")
    return r.json()["choices"][0]["message"]["content"].strip()


PROVIDERS = {"gemini": _gemini, "groq": _groq}


def generate(system: str, messages: list[dict]) -> tuple[str, str]:
    """Returns (text, provider_name). Raises LLMError if every provider fails."""
    first = settings.LLM.get("PROVIDER", "gemini")
    if first == "none":
        raise LLMError("LLM disabled")
    order = [first] + [p for p in PROVIDERS if p != first]
    errors = []
    for name in order:
        fn = PROVIDERS.get(name)
        if not fn:
            continue
        try:
            return fn(system, messages), name
        except (LLMError, requests.RequestException, ValueError) as exc:
            errors.append(f"{name}: {exc}")
            log.warning("LLM provider %s failed: %s", name, exc)
    raise LLMError("; ".join(errors))
