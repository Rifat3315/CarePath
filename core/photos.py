"""
Page photos (free under the Unsplash License — https://unsplash.com/license; attribution not required).

Offline use: run `python manage.py download_photos` once (needs internet). It saves every photo as
static/img/photos/<name>.jpg, e.g. static/img/photos/hero.jpg. When that file exists the site uses it,
so photos work without internet. If a file is missing, the photo is loaded from Unsplash instead
(and offline the banner falls back to a teal colour).

To use a different picture for a page, just replace static/img/photos/<name>.jpg with your own JPG
(keep the same file name).
"""
from pathlib import Path

from django.conf import settings
from django.templatetags.static import static

LOCAL_DIR = Path(settings.BASE_DIR) / "static" / "img" / "photos"

PHOTOS = {
    # people & care
    "hero": "1631217868264-e5b90bb7e133",       # doctor talking with a patient
    "checker": "1532938911079-1b06ac7ceec7",    # doctor with stethoscope
    "consult": "1666214277730-e9c7e755e5a3",    # doctor and patient in clinic
    "doctor-desk": "1758691463384-771db2f192b3",
    "laptop": "1576091160550-2173dba999ef",     # stethoscope next to a laptop
    "phone": "1576091160399-112ba8d25d1d",      # doctor using a phone
    "bedside": "1581056771107-24ca5f033842",
    "coat": "1659989693409-5adc97274bed",
    # hospitals
    "hospital": "1586773860418-d37222d8fce3",
    "hospital-2": "1587351021759-3e566b6af7cc",
    "hospital-3": "1587351021821-f871837248c6",
    # food & shop
    "market": "1488459716781-31db52582fe9",
    "market-2": "1705928629040-c701a1e70531",
    "vegetables": "1542838132-92c53300491e",
    "fruits": "1610832958506-aa56368176cf",
    "greens": "1590779033100-9f60a05a013d",
    "produce": "1579113800032-c38bd7635818",
    "salad": "1512621776951-a57141f2eefd",
    "salad-2": "1505253716362-afaea1d3d1af",
    "healthy-plate": "1490645935967-10de6ba17061",
    "fruit-bowl": "1467453678174-768ec283a940",
    "breakfast": "1494390248081-4e521a5940db",
    "lentils": "1708436477916-f97964f3ccf1",
    "nuts": "1543158181-1274e5362710",
    "eggs": "1569288052389-dac9b01c9c05",
    "honey": "1555211652-5c6222f971bc",
    "tea": "1712056407267-1a38c7024a8f",
    "bp-monitor": "1615486511484-92e172cc4fe0",
    "beans": "1612869538502-b5baa439abd7",
    "beans-2": "1542990253-a781e04c0082",
    "sanitiser": "1608564348103-2b78891150cf",
}

CATEGORY_PHOTO = {
    "fresh-fruits": "fruits",
    "vegetables": "vegetables",
    "grains-pulses": "lentils",
    "dairy-protein": "eggs",
    "nuts-seeds": "nuts",
    "drinks-pantry": "tea",
    "health-devices": "bp-monitor",
    "hygiene-care": "sanitiser",
}

# several photos per category so neighbouring product cards don't look identical
CATEGORY_VARIANTS = {
    "fresh-fruits": ["fruits", "fruit-bowl", "market"],
    "vegetables": ["vegetables", "greens", "produce"],
    "grains-pulses": ["lentils", "beans", "beans-2"],
    "dairy-protein": ["eggs", "breakfast"],
    "nuts-seeds": ["nuts"],
    "drinks-pantry": ["tea", "honey"],
    "health-devices": ["bp-monitor"],
    "hygiene-care": ["sanitiser"],
}


PRODUCT_DIR = Path(settings.BASE_DIR) / "static" / "img" / "products"


def product_photo_key(product):
    """Uploaded image (admin) > downloaded photo (static/img/products/<slug>.jpg) > a photo of its category."""
    if getattr(product, "image", None):
        return "media:" + product.image.url
    if (PRODUCT_DIR / f"{product.slug}.jpg").exists():
        return f"products/{product.slug}"
    options = CATEGORY_VARIANTS.get(product.category.slug) or ["produce"]
    return options[product.pk % len(options)]


def download_url(key, width=1600):
    """Direct download link for one photo (JPG)."""
    return f"https://images.unsplash.com/photo-{PHOTOS[key]}?fm=jpg&q=75&fit=crop&w={width}"


def photo_url(key, width=1600, height=None):
    if key.startswith("media:"):
        return key[len("media:"):]
    if key.startswith("products/"):
        return static(f"img/{key}.jpg")
    if (LOCAL_DIR / f"{key}.jpg").exists():
        return static(f"img/photos/{key}.jpg")
    value = PHOTOS.get(key, key)
    url = f"https://images.unsplash.com/photo-{value}?auto=format&fit=crop&q=70&w={int(width)}"
    if height:
        url += f"&h={int(height)}"
    return url
