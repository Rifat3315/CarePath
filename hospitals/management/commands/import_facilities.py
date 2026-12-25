"""
Import health facilities from a CSV file: the DGHS Facility Registry, an OpenStreetMap / healthsites export
(e.g. "Bangladesh Health Facilities" on data.humdata.org) or the sample file.

    python manage.py import_facilities data/facilities_sample.csv
    python manage.py import_facilities dghs_export.csv --source "DGHS Facility Registry" --real
    python manage.py import_facilities osm_export.csv --source "OpenStreetMap contributors (ODbL)" --real
    python manage.py import_facilities file.csv --dry-run

Recognised columns (case-insensitive; extra columns are ignored):
    name | facility_name | organization_name        (required)
    facility_type | type | organization_type        e.g. "Upazila Health Complex", "District Hospital"
    division, district, upazila | thana, address, phone | mobile | contact
    (district may be missing when latitude/longitude are given: the nearest district town is used)
    latitude | lat, longitude | lng | lon
    emergency (yes/no), specialties (slugs separated by ';', or '*' for all), dghs_code | code | org_code
    is_demo (yes/no)

If 'specialties' is empty, sensible defaults are used by facility type
(e.g. Upazila Health Complex -> general physician + emergency).
"""
import csv

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils.text import slugify

from health.models import Specialty
from hospitals.locations import division_of, match_dhaka_area, nearest_district, normalise_district
from hospitals.models import Hospital

T = Hospital.FacilityType
DEFAULT_SPECIALTIES = {
    T.UPAZILA: ["general-medicine", "emergency"],
    T.DISTRICT: ["general-medicine", "general-surgery", "emergency"],
    T.MEDICAL_COLLEGE: ["*"],
    T.SPECIALISED: ["general-medicine"],
    T.PRIVATE: ["general-medicine"],
    T.CLINIC: ["general-medicine"],
}
EMERGENCY_BY_DEFAULT = {T.UPAZILA, T.DISTRICT, T.MEDICAL_COLLEGE}
ALIASES = {
    "name": ["name", "facility_name", "organization_name", "org_name", "facility", "name:en"],
    "facility_type": ["facility_type", "type", "organization_type", "org_type", "nature of facility", "healthcare", "amenity"],
    "division": ["division"],
    "district": ["district", "zila", "zilla", "addr:district", "addr:city", "city"],
    "upazila": ["upazila", "thana", "upazila/thana"],
    "address": ["address", "location", "addr:full", "addr:street"],
    "phone": ["phone", "mobile", "contact", "telephone", "contact:phone"],
    "latitude": ["latitude", "lat", "y"],
    "longitude": ["longitude", "lng", "lon", "long", "x"],
    "emergency": ["emergency", "has_emergency"],
    "specialties": ["specialties", "specialities"],
    "dghs_code": ["dghs_code", "code", "org_code", "facility_code"],
    "is_demo": ["is_demo", "sample"],
    "website": ["website", "url"],
}


def facility_type_from(text):
    t = (text or "").lower().replace("_", " ")
    if t.replace(" ", "_") in set(T.values):
        return t.replace(" ", "_")
    if "upazila" in t or "uhc" in t:
        return T.UPAZILA
    if "medical college" in t:
        return T.MEDICAL_COLLEGE
    if "district" in t or "sadar" in t or "general hospital" in t:
        return T.DISTRICT
    if "special" in t or "institute" in t:
        return T.SPECIALISED
    if "clinic" in t or "diagnostic" in t:
        return T.CLINIC
    return T.PRIVATE


def yes(v, default=False):
    if v is None or str(v).strip() == "":
        return default
    return str(v).strip().lower() in {"1", "yes", "y", "true", "t"}


def num(v):
    try:
        return float(v) if str(v).strip() else None
    except ValueError:
        return None


class Command(BaseCommand):
    help = "Import hospitals / health facilities from CSV (DGHS facility registry export or the sample file)."

    def add_arguments(self, parser):
        parser.add_argument("csv_path")
        parser.add_argument("--source", default="CSV import")
        parser.add_argument("--real", action="store_true", help="Mark imported rows as verified (not demo) unless the file says otherwise.")
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, **opts):
        try:
            f = open(opts["csv_path"], newline="", encoding="utf-8-sig")
        except OSError as exc:
            raise CommandError(exc)
        with f:
            reader = csv.DictReader(f)
            headers = {h.strip().lower(): h for h in (reader.fieldnames or [])}
            cols = {k: next((headers[a] for a in names if a in headers), None) for k, names in ALIASES.items()}
            if not cols["name"] or not (cols["district"] or cols["latitude"]):
                raise CommandError("CSV needs a 'name' column and a 'district' column (or latitude/longitude).")
            rows = list(reader)

        all_specs = {s.slug: s for s in Specialty.objects.all()}
        created = updated = skipped = 0
        problems = []
        with transaction.atomic():
            for i, row in enumerate(rows, start=2):
                get = lambda k: (row.get(cols[k]) or "").strip() if cols[k] else ""
                name, district = get("name"), normalise_district(get("district"))
                lat, lng = num(get("latitude")), num(get("longitude"))
                if not district and lat is not None and lng is not None and 20 < lat < 27 and 88 < lng < 93:
                    district = nearest_district(lat, lng)   # approximate: nearest district town
                if not name or not district:
                    skipped += 1
                    problems.append(f"line {i}: missing name or unknown district '{get('district')}'")
                    continue
                ftype = facility_type_from(get("facility_type"))
                spec_text = get("specialties")
                wanted = [s.strip() for s in spec_text.split(";") if s.strip() and s.strip() != "-"] if spec_text else DEFAULT_SPECIALTIES[ftype]
                specs = list(all_specs.values()) if "*" in wanted else [all_specs[s] for s in wanted if s in all_specs]
                emergency = yes(get("emergency"), default=ftype in EMERGENCY_BY_DEFAULT)
                if emergency and "emergency" in all_specs and all_specs["emergency"] not in specs:
                    specs.append(all_specs["emergency"])
                code = get("dghs_code")
                slug = slugify(f"{name}-{district}")[:100] + (f"-{code}" if code else "")
                defaults = {
                    "name": name[:180], "facility_type": ftype, "district": district,
                    "division": division_of(district), "upazila": get("upazila")[:60], "address": get("address")[:255] or district,
                    "area": (match_dhaka_area(get("upazila") or get("address")) or "") if district == "Dhaka" else "",
                    "phone": get("phone")[:40], "latitude": lat, "longitude": lng,
                    "has_emergency": emergency, "dghs_code": code, "source": opts["source"][:60],
                    "is_demo": yes(get("is_demo"), default=not opts["real"]), "website": get("website"),
                }
                if opts["dry_run"]:
                    created += 1
                    continue
                lookup = {"dghs_code": code} if code else {"slug": slug}
                obj, was_created = Hospital.objects.update_or_create(**lookup, defaults={**defaults, "slug": slug})
                obj.specialties.set(specs)
                created += was_created
                updated += not was_created
            if opts["dry_run"]:
                transaction.set_rollback(True)

        verb = "Would import" if opts["dry_run"] else "Imported"
        self.stdout.write(self.style.SUCCESS(f"{verb}: {created} new, {updated} updated, {skipped} skipped."))
        for p in problems[:20]:
            self.stdout.write(self.style.WARNING("  " + p))
