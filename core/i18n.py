"""
Site language: English or Bangla (বাংলা).

How it works
  1. The navbar switch posts to Django's built-in /i18n/setlang/ view, which saves the choice in a cookie.
  2. LocaleMiddleware (config/settings.py) reads that cookie on every request and activates the language.
  3. Our own text is written in English in the templates: {% t "Find a hospital" %}.
     tr() looks the English text up in BN (core/translations_bn.py) and returns the Bangla text when
     the active language is Bangla. Missing entries simply stay in English.
  4. Database content keeps a Bangla copy in a *_bn field (name_bn, description_bn, ...);
     loc(obj, "name") picks the right one.
"""
from django.utils.functional import lazy
from django.utils.translation import get_language

from .translations_bn import AREA_BN, BN

BN_DIGITS = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")


def is_bn():
    return (get_language() or "en").startswith("bn")


def tr(text):
    """English -> Bangla (when the site is in Bangla)."""
    if not is_bn() or not text:
        return text
    return BN.get(str(text), text)


tr_lazy = lazy(tr, str)  # for form labels and other text defined at import time


def loc(obj, field):
    """The Bangla copy of a model field (field + '_bn') when the site is in Bangla, else the English one."""
    if obj is None:
        return ""
    if is_bn():
        value = getattr(obj, f"{field}_bn", "")
        if value:
            return value
    if field == "name" and hasattr(obj, "name_en"):  # products: 'Guava (Peyara)' -> 'Guava'
        return obj.name_en
    return getattr(obj, field, "")


def digits(value):
    """Bangla digits in Bangla mode: 120 -> ১২০."""
    text = str(value)
    return text.translate(BN_DIGITS) if is_bn() else text


def area(name):
    return AREA_BN.get(name, name) if is_bn() else name
