import re

from django import template
from django.utils.html import escape
from django.utils.safestring import mark_safe

from core import i18n

register = template.Library()


@register.filter
def simple_md(text):
    """Very small, safe markdown subset for assistant replies: **bold**, bullet lists, line breaks."""
    html_lines, in_list = [], False
    for raw in escape(text or "").split("\n"):
        line = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", raw.strip())
        if re.match(r"^[-*•]\s+", line):
            if not in_list:
                html_lines.append("<ul>")
                in_list = True
            html_lines.append("<li>" + re.sub(r"^[-*•]\s+", "", line) + "</li>")
            continue
        if in_list:
            html_lines.append("</ul>")
            in_list = False
        if line:
            html_lines.append(f"<p>{line}</p>")
    if in_list:
        html_lines.append("</ul>")
    return mark_safe("".join(html_lines))


URGENCY = {
    "emergency": ("danger", "bi-exclamation-octagon", "Emergency"),
    "doctor": ("warning", "bi-person-badge", "See a doctor soon"),
    "mild": ("success", "bi-house-heart", "Mild: self-care"),
}


@register.filter
def urgency_color(value):
    return URGENCY.get(value, URGENCY["doctor"])[0]


@register.filter
def urgency_icon(value):
    return URGENCY.get(value, URGENCY["doctor"])[1]


@register.filter
def urgency_label(value):
    return i18n.tr(URGENCY.get(value, URGENCY["doctor"])[2])


@register.filter
def taka(value):
    try:
        v = float(value)
    except (TypeError, ValueError):
        return value
    text = f"{v:,.0f}" if v == int(v) else f"{v:,.2f}"
    return "৳" + i18n.digits(text)


# ---------------------------------------------------------------------------
# Language (see core/i18n.py)
# ---------------------------------------------------------------------------
@register.simple_tag
def t(text, **values):
    """{% t "Find a hospital" %}  or  {% t "{n} products" n=count %}"""
    out = i18n.tr(text)
    if values:
        out = out.format(**{k: i18n.digits(f"{v:,}") if isinstance(v, int) else v for k, v in values.items()})
    return out


@register.filter(name="t")
def t_filter(text):
    """{{ some_variable|t }} for text that comes from Python (labels, statuses, messages)."""
    return i18n.tr(text)


@register.filter
def loc(obj, field):
    """{{ product|loc:"name" }} -> Bangla name in Bangla mode."""
    return i18n.loc(obj, field)


@register.filter
def num(value):
    """{{ 12|num }} -> ১২ in Bangla mode."""
    return i18n.digits(value)


@register.filter
def area(name):
    return i18n.area(name)


@register.simple_tag(takes_context=True)
def query_replace(context, **kwargs):
    q = context["request"].GET.copy()
    for k, v in kwargs.items():
        if v in (None, ""):
            q.pop(k, None)
        else:
            q[k] = v
    return q.urlencode()


# ---------------------------------------------------------------------------
# Photos (see core/photos.py)
# ---------------------------------------------------------------------------
from core import photos as _photos  # noqa: E402


@register.simple_tag
def photo(key, width=1200, height=None):
    """{% photo 'salad' 800 %} -> image URL"""
    return _photos.photo_url(key, width, height)


@register.simple_tag
def photo_bg(key, width=1600):
    """style="{% photo_bg 'market' %}" -> sets the --photo CSS variable used by .photo-banner / .photo-card"""
    return mark_safe(f"--photo:url('{_photos.photo_url(key, width)}')")


@register.filter
def category_photo(slug):
    return _photos.CATEGORY_PHOTO.get(slug, "produce")


@register.filter
def product_photo(product):
    return _photos.product_photo_key(product)


@register.filter
def place(hospital):
    """'Mirpur, Dhaka' / 'Sadar, Bogura' in the chosen language."""
    return ", ".join(i18n.area(p) for p in hospital.place())
