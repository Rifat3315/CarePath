"""
Language handling for the assistant: English, Bangla (বাংলা) and Banglish (Bangla written in English letters).

detect()  -> "en" | "bn" | "banglish"
expand()  -> adds English search words for Bangla/Banglish terms so retrieval finds the right content
"""
from __future__ import annotations

import re

BANGLA_RE = re.compile(r"[ঀ-৿]")

# Common Banglish words (not normal English words)
BANGLISH_MARKERS = {
    "ami", "amar", "amake", "apni", "apnar", "tumi", "tomar", "ki", "kon", "keno", "kivabe", "kibhabe", "kothay", "kothai",
    "hole", "hoy", "hocche", "hoyeche", "korbo", "korte", "kore", "khabo", "khabar", "khaben", "dekhabo", "dekhan",
    "bhalo", "valo", "ache", "ase", "nai", "nei", "jor", "byatha", "betha", "kache", "kase", "koto", "kemon", "ar", "er",
    "theke", "jonno", "jnno", "dorkar", "lagbe", "parbo", "pari", "daktar", "oshudh", "osud", "oushodh", "fol", "pani",
    "beshi", "kom", "shathe", "sathe", "naki", "ekhon", "kalke", "aj", "din", "dhore", "matha", "pet", "gola", "buke",
}

# Banglish / Bangla term -> English search words
TERM_MAP = {
    # food & diet
    "khabar": "food diet", "khabo": "food eat diet", "khaben": "food eat diet", "খাবার": "food diet", "খাব": "food eat diet",
    "fol": "fruit", "ফল": "fruit", "pani": "water hydrating", "পানি": "water hydrating", "dudh": "milk", "দুধ": "milk",
    "shobji": "vegetable", "sobji": "vegetable", "সবজি": "vegetable", "chini": "sugar", "চিনি": "sugar",
    # care
    "daktar": "doctor specialist", "doctor": "doctor specialist", "ডাক্তার": "doctor specialist", "বিশেষজ্ঞ": "specialist",
    "haspatal": "hospital", "hospital": "hospital", "হাসপাতাল": "hospital", "kache": "near nearest", "kase": "near nearest",
    "কাছে": "near nearest", "emergency": "emergency", "জরুরি": "emergency", "test": "test", "পরীক্ষা": "test",
    # conditions (Banglish + Bangla)
    "jor": "fever", "জ্বর": "fever", "dengue": "dengue", "ডেঙ্গু": "dengue", "diabetes": "diabetes", "ডায়াবেটিস": "diabetes",
    "sugar": "diabetes sugar", "pressure": "blood pressure hypertension", "প্রেশার": "blood pressure hypertension",
    "রক্তচাপ": "blood pressure hypertension", "gastric": "acidity gerd", "গ্যাস্ট্রিক": "acidity gerd", "acidity": "acidity gerd",
    "jondis": "jaundice hepatitis", "জন্ডিস": "jaundice hepatitis", "cancer": "cancer oncologist", "ক্যান্সার": "cancer oncologist",
    "kashi": "cough", "কাশি": "cough", "sordi": "cold runny nose", "সর্দি": "cold runny nose", "rokto": "blood anaemia",
    "রক্তস্বল্পতা": "anaemia iron", "hart": "heart", "heart": "heart cardiologist", "হার্ট": "heart cardiologist",
    "chokh": "eye", "চোখ": "eye", "dat": "dental", "chamra": "skin", "চামড়া": "skin", "bachcha": "child", "শিশু": "child",
    "thyroid": "thyroid", "থাইরয়েড": "thyroid", "kidney": "kidney", "কিডনি": "kidney", "hatu": "knee joint", "হাঁটু": "knee joint",
    "masha": "mosquito", "মশা": "mosquito", "diarrhea": "diarrhoea", "patla paykhana": "diarrhoea", "ডায়রিয়া": "diarrhoea",
    # shop
    "order": "order", "অর্ডার": "order", "delivery": "delivery", "ডেলিভারি": "delivery", "batil": "cancel", "বাতিল": "cancel",
    "dam": "price", "দাম": "price", "kinbo": "buy shop", "কিনব": "buy shop", "payment": "payment", "bkash": "payment", "বিকাশ": "payment", "card": "payment sslcommerz",
}


def detect(text: str) -> str:
    text = text or ""
    letters = [c for c in text if c.isalpha()]
    if letters and sum(bool(BANGLA_RE.match(c)) for c in letters) / len(letters) > 0.3:
        return "bn"
    words = set(re.findall(r"[a-z]+", text.lower()))
    if len(words & BANGLISH_MARKERS) >= 2 or (len(words) <= 3 and words & BANGLISH_MARKERS - {"ar", "er", "ki", "din"}):
        return "banglish"
    return "en"


def expand(text: str) -> str:
    """Return the text plus English equivalents of Bangla/Banglish terms, for retrieval."""
    t = (text or "").lower()
    extra = [en for term, en in TERM_MAP.items() if term in t]
    try:
        from health.triage import match_free_text
        from health.models import Symptom

        slugs = match_free_text(text)
        extra += list(Symptom.objects.filter(slug__in=slugs).values_list("name", flat=True))
    except Exception:  # retrieval must never fail because of expansion
        pass
    try:
        from health.models import Condition, Specialty

        for name, name_bn in Condition.objects.exclude(name_bn="").values_list("name", "name_bn"):
            if name_bn.split(" ")[0] in text:
                extra.append(name)
        for name, name_bn in Specialty.objects.exclude(name_bn="").values_list("name", "name_bn"):
            if name_bn.split(" ")[0] in text:
                extra.append(name)
    except Exception:
        pass
    return text + (" " + " ".join(extra) if extra else "")


LANGUAGE_INSTRUCTION = {
    "en": "The user wrote in English. Reply in simple English.",
    "bn": "The user wrote in Bangla. Reply ONLY in Bangla (Bengali script), in simple everyday words.",
    "banglish": "The user wrote in Banglish (Bangla written with English letters). Reply in Banglish the same way "
                "(Bangla language, English letters), in simple everyday words.",
}
