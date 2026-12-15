"""
python manage.py download_photos

Downloads every page photo once into static/img/photos/ so the site works offline.
Safe to run again: photos that are already downloaded are skipped (use --force to re-download).
"""
import requests
from django.core.management.base import BaseCommand

from core.photos import LOCAL_DIR, PHOTOS, download_url


class Command(BaseCommand):
    help = "Download all page photos into static/img/photos/ for offline use"

    def add_arguments(self, parser):
        parser.add_argument("--force", action="store_true", help="download again even if the file exists")
        parser.add_argument("--width", type=int, default=1600)

    def handle(self, *args, **opts):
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
        self.stdout.write(self.style.SUCCESS(f"Done: {ok} downloaded, {skipped} already there, {failed} failed."))
        self.stdout.write(f"Folder: {LOCAL_DIR}")
