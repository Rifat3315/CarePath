"""
python manage.py download_photos

1. Page photos (Unsplash) -> static/img/photos/
2. One real photo per product (Wikipedia / Wikimedia Commons) -> static/img/products/, credits in credits.json
Safe to run again: photos that are already downloaded are skipped (use --force to re-download).
"""
import json

import requests
from django.core.management.base import BaseCommand
from django.utils.html import strip_tags

from catalog.models import Product
from core.photos import LOCAL_DIR, PHOTOS, PRODUCT_DIR, download_url
from core.product_photos import ARTICLES, KEYWORDS

WIKI_API = "https://en.wikipedia.org/w/api.php"
HEADERS = {"User-Agent": "CarePath-student-project/1.0 (academic practicum; contact: admin@carepath.local)"}


PHOTO_EXT = (".jpg", ".jpeg")


def keyword_photo(title, words, width):
    """A photo in the article whose file name contains one of `words` (e.g. 'fruit'), or None."""
    r = requests.get(WIKI_API, headers=HEADERS, timeout=30, params={
        "action": "query", "format": "json", "redirects": 1, "titles": title, "prop": "images", "imlimit": 100})
    files = [i["title"].split(":", 1)[1] for p in r.json().get("query", {}).get("pages", {}).values()
             for i in p.get("images", [])]
    files = [f for f in files if f.lower().endswith(PHOTO_EXT)]
    for w in words:
        for f in files:
            if w.lower() in f.lower().replace("_", " ") or w.lower() in f.lower():
                return file_info(f, width)
    return None


def wiki_photo(titles, width=800, words=None):
    """First of `titles` whose Wikipedia article has a lead picture -> (jpg url, credit dict) or None.
    With `words`, a photo whose file name contains one of them is preferred over the lead picture."""
    for t in titles if words else []:
        found = keyword_photo(t, words, width)
        if found:
            return found
    r = requests.get(WIKI_API, headers=HEADERS, timeout=30, params={
        "action": "query", "format": "json", "redirects": 1, "titles": "|".join(titles),
        "prop": "pageimages", "piprop": "name"})
    pages = r.json().get("query", {}).get("pages", {})
    found = {}
    for page in pages.values():
        if page.get("pageimage"):
            found[page["title"].lower()] = page["pageimage"]
    redirects = {x["from"].lower(): x["to"].lower() for x in r.json().get("query", {}).get("redirects", [])}
    normal = {x["from"].lower(): x["to"].lower() for x in r.json().get("query", {}).get("normalized", [])}
    for t in titles:
        key = t.lower()
        key = normal.get(key, key)
        key = redirects.get(key, key)
        if key in found:
            return file_info(found[key], width)
    return None


def file_info(filename, width):
    r = requests.get(WIKI_API, headers=HEADERS, timeout=30, params={
        "action": "query", "format": "json", "titles": f"File:{filename}", "prop": "imageinfo",
        "iiprop": "url|extmetadata", "iiurlwidth": width})
    page = next(iter(r.json()["query"]["pages"].values()))
    info = page["imageinfo"][0]
    meta = info.get("extmetadata", {})
    credit = {
        "file": filename, "page": info.get("descriptionurl", ""),
        "author": strip_tags(meta.get("Artist", {}).get("value", "")).strip()[:120] or "Wikimedia Commons",
        "licence": meta.get("LicenseShortName", {}).get("value", ""),
    }
    return info.get("thumburl") or info["url"], credit


class Command(BaseCommand):
    help = "Download all page photos into static/img/photos/ for offline use"

    def add_arguments(self, parser):
        parser.add_argument("--force", action="store_true", help="download again even if the file exists")
        parser.add_argument("--width", type=int, default=1600)
        parser.add_argument("--products", nargs="+", metavar="SLUG",
                            help="only (re)download these product photos, e.g. --products bitter-gourd-korola")

    def handle(self, *args, **opts):
        if opts["products"]:
            return self.products(True, only=opts["products"])
        LOCAL_DIR.mkdir(parents=True, exist_ok=True)
        ok = skipped = failed = 0
        for key in PHOTOS:
            target = LOCAL_DIR / f"{key}.jpg"
            if target.exists() and not opts["force"]:
                skipped += 1
                continue
            try:
                r = requests.get(download_url(key, opts["width"]), timeout=60)
                r.raise_for_status()
                if not r.headers.get("Content-Type", "").startswith("image/"):
                    raise ValueError(f"not an image ({r.headers.get('Content-Type')})")
                target.write_bytes(r.content)
                ok += 1
                self.stdout.write(f"  saved {target.name:22} {len(r.content) // 1024} KB")
            except Exception as exc:  # noqa: BLE001
                failed += 1
                self.stdout.write(self.style.ERROR(f"  failed {key}: {exc}"))
        self.stdout.write(self.style.SUCCESS(f"Page photos: {ok} downloaded, {skipped} already there, {failed} failed."))
        self.products(opts["force"])

    def products(self, force, only=None):
        PRODUCT_DIR.mkdir(parents=True, exist_ok=True)
        credits_file = PRODUCT_DIR / "credits.json"
        credits = json.loads(credits_file.read_text(encoding="utf-8")) if credits_file.exists() else {}
        ok = skipped = failed = 0
        products = Product.objects.filter(slug__in=only) if only else Product.objects.all()
        for p in products:
            target = PRODUCT_DIR / f"{p.slug}.jpg"
            if target.exists() and not force and not only:
                skipped += 1
                continue
            titles = ARTICLES.get(p.slug) or [p.name_en]
            try:
                found = wiki_photo(titles, words=KEYWORDS.get(p.slug))
                if not found:
                    raise ValueError("no picture on Wikipedia")
                url, credit = found
                if url.lower().endswith((".svg", ".png", ".gif")) and "thumb" not in url:
                    raise ValueError("not a photo")
                r = requests.get(url, headers=HEADERS, timeout=60)
                r.raise_for_status()
                target.write_bytes(r.content)
                credits[p.slug] = {"product": p.name_en, **credit}
                ok += 1
                self.stdout.write(f"  saved {target.name:34} ({credit['licence'] or 'see page'})")
            except Exception as exc:  # noqa: BLE001
                failed += 1
                self.stdout.write(self.style.WARNING(f"  no photo for {p.name_en}: {exc} (category photo is used)"))
        credits_file.write_text(json.dumps(credits, ensure_ascii=False, indent=1), encoding="utf-8")
        self.stdout.write(self.style.SUCCESS(f"Product photos: {ok} downloaded, {skipped} already there, {failed} without a photo."))
        self.stdout.write(f"Folders: {LOCAL_DIR} and {PRODUCT_DIR}")
