"""
Build data/bangladesh_hospitals.csv from the OpenStreetMap health-facility export of Bangladesh
("Bangladesh Health Facilities (OpenStreetMap Export)", HOT / data.humdata.org, GeoPackage format).

    python data/build_bangladesh_csv.py path/to/health_facilities.gpkg

What it keeps
  * hospitals, clinics and health centres that have a name (pharmacies, labs, dental, vet, homeopathy,
    nursing colleges etc. are dropped)
  * outside Dhaka district only: Dhaka has its own checked list in data/dhaka_hospitals.csv
  * one row per place: duplicates with the same name within 2 km are merged (OSM often has a point and
    a building outline for the same hospital)
The export already says which division / district / upazila each place is in (adm1 / adm2 / adm3).
Facility type, specialties and emergency are inferred from the name (see classify() below) — review in the admin.

No GIS library is needed: a GeoPackage is a SQLite file, and its geometry header holds the bounding box,
whose centre is used as the location.

Map data © OpenStreetMap contributors, available under the Open Database Licence (ODbL).
"""
import csv
import re
import sqlite3
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "data"))
from build_dhaka_csv import GENERAL_SET, RULES  # noqa: E402
from hospitals.locations import haversine_km, normalise_district  # noqa: E402

OUT = ROOT / "data" / "bangladesh_hospitals.csv"
KEEP_TYPES = {"hospital", "clinic", "health_post", "centre", "birthing_center"}
NOT_A_HOSPITAL = re.compile(
    r"pharma|pharmecy|phermacy|farmacy|drug|medicine corner|medicin corner|medical hall|medical store|\bstore\b|homeo|homio|homoeo|unani|ayurved|herbal|"
    r"dental|\bdent\b|tooth|digilab|veterinar|\bvet\b|animal|livestock|optic|\blab\b|laboratory|x-?ray|nursing college|nursing institute|"
    r"institute of health technology|\bimt\b|training|office|godown|warehouse|\bmosque\b|school|bank\b")
DIAGNOSTIC_ONLY = re.compile(r"diag|digon|dygon|imaging|pathology")


def point(blob):
    """Centre of a GeoPackage geometry (from its bounding-box header, or the WKB point)."""
    if not blob or blob[:2] != b"GP":
        return None
    flags = blob[3]
    order = "<" if flags & 1 else ">"
    env = (flags >> 1) & 7
    if env:
        minx, maxx, miny, maxy = struct.unpack(order + "4d", blob[8:40])
        return (miny + maxy) / 2, (minx + maxx) / 2
    wkb = blob[8:]
    o = "<" if wkb[0] == 1 else ">"
    if struct.unpack(o + "I", wkb[1:5])[0] % 1000 == 1:  # Point
        x, y = struct.unpack(o + "2d", wkb[5:21])
        return y, x
    return None


def classify(name):
    """(facility_type, specialties, emergency) from the name, following Bangladesh's public system."""
    n = name.lower()
    if "medical college" in n and "nursing" not in n:
        return "medical_college", GENERAL_SET + ["oncology", "psychiatry", "emergency"], True
    if re.search(r"upazila health|upozila|health complex|\buhc\b|thana health", n):
        return "uhc", ["general-medicine", "gynecology", "emergency"], True
    first = n.split()[0] if n.split() else ""
    town_general = "general hospital" in n and (normalise_district(first) or first in {"sadar", "district", "govt", "government"})
    if town_general or re.search(r"district hospital|sadar hospital|zilla|zila hospital|250 bed|200 bed|100 bed", n):
        return "district", ["general-medicine", "general-surgery", "gynecology", "pediatrics", "orthopedics", "emergency"], True
    for pattern, ftype, specs, er in RULES:
        if re.search(pattern, n):
            return ftype, list(specs) + (["emergency"] if er else []), er
    if re.search(r"clinic|cent(re|er)|health care|healthcare|nursing home|narsing home|family welfare|community|dispensary", n):
        return "clinic", ["general-medicine"], False
    return "private", ["general-medicine", "general-surgery", "gynecology"], False


def same_place_key(n):
    """'Shahid X Medical College' and 'Shaheed X Medical College Hospital Ltd' -> the same key."""
    n = re.sub(r"\bshahid\b", "shaheed", n)
    n = re.sub(r"\b(hospital|and|ltd|limited|pvt|private)\b|&", " ", n)
    return re.sub(r"[^a-z]", "", n)


def clean(name):
    if re.search(r"[A-Za-z]", name):  # keep the English name; Bangla goes away (shown names are English)
        name = re.sub(r"\(?[\u0980-\u09FF][\u0980-\u09FF\s:.,()]*\)?", " ", name)
    name = re.sub(r",\s*(general |government |specialized |specialised )?hospital\s*$", "", name, flags=re.I)  # OSM tag text
    name = re.sub(r"\s+", " ", name).strip(" ,;.-()")
    name = re.sub(r"^[^A-Za-z]+", "", name).replace("\"", "")  # "__ Eye Hospital" -> "Eye Hospital"
    head = name.split(",")[0]
    if head != name and re.search(r"hospital|clinic|cent(re|er)|complex|college|institute|foundation|home", head, re.I):
        name = head  # drop the address OSM contributors often append after a comma
    if name.isupper() and len(name) > 5:
        name = name.title()
    return name.replace(";", " / ")


def main(gpkg):
    db = sqlite3.connect(gpkg)
    rows = db.execute("""select geom, coalesce(nullif(name_en, ''), name), name_bn, amenity, healthcare,
                                adm1_name, adm2_name, adm3_name, addr_full from health_facilities""").fetchall()
    dhaka = [(float(r["latitude"]), float(r["longitude"]))
             for r in csv.DictReader(open(ROOT / "data" / "dhaka_hospitals.csv", encoding="utf-8")) if r["latitude"]]
    kept, dropped = [], {"type": 0, "no name": 0, "not a hospital": 0, "dhaka": 0, "duplicate": 0, "no district": 0}
    for geom, name, name_bn, amenity, healthcare, division, district, upazila, addr in rows:
        if amenity not in KEEP_TYPES and healthcare not in KEEP_TYPES:
            dropped["type"] += 1
            continue
        if not name or not re.search(r"[A-Za-z]", name):
            dropped["no name"] += 1
            continue
        name = clean(name)
        n = name.lower()
        if NOT_A_HOSPITAL.search(n) or (DIAGNOSTIC_ONLY.search(n) and not re.search(r"hospital|clinic", n)):
            dropped["not a hospital"] += 1
            continue
        d = normalise_district(district)
        pt = point(geom)
        if not d or not pt:
            dropped["no district"] += 1
            continue
        if d == "Dhaka" or any(haversine_km(*pt, *x) < 0.15 for x in dhaka):
            dropped["dhaka"] += 1
            continue
        key = same_place_key(n)
        twin = next((i for i, (k, p, _) in enumerate(kept) if k == key and haversine_km(*pt, *p) < 2), None)
        if twin is not None and len(name) <= len(kept[twin][2]["name"]):
            dropped["duplicate"] += 1
            continue
        if twin is not None:  # keep the fuller name, e.g. "... Medical College Hospital"
            kept.pop(twin)
            dropped["duplicate"] += 1
        ftype, specs, er = classify(name)
        if amenity == "clinic" and ftype == "private":
            ftype, specs = "clinic", ["general-medicine"]
        kept.append((key, pt, {
            "name": name, "facility_type": ftype, "division": division or "", "district": d, "upazila": upazila or "",
            "address": (addr or ", ".join(x for x in [upazila, d] if x))[:255], "phone": "",
            "latitude": f"{pt[0]:.6f}", "longitude": f"{pt[1]:.6f}", "emergency": "yes" if er else "no",
            "specialties": ";".join(dict.fromkeys(specs)), "dghs_code": "", "is_demo": "no",
        }))
    fields = ["name", "facility_type", "division", "district", "upazila", "address", "phone", "latitude", "longitude",
              "emergency", "specialties", "dghs_code", "is_demo"]
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for _, _, row in sorted(kept, key=lambda k: (k[2]["district"], k[2]["name"])):
            w.writerow(row)
    print(f"{len(kept)} facilities in {len({k[2]['district'] for k in kept})} districts -> {OUT}")
    print("dropped:", dropped)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else str(ROOT / "data" / "health_facilities.gpkg"))
