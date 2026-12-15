"""
Build data/dhaka_hospitals.csv from an OpenStreetMap (Nominatim) export of hospitals in and around Dhaka.

Input : data/dhaka_osm_raw.json
        rows of [name, lat, lon, suburb, district_override, emergency(0/1), phone, website]
        collected with Nominatim `amenity=hospital` searches over a grid covering Dhaka city, Savar,
        Keraniganj and Tongi (non-hospitals such as pharmacies, labs, dental and vet clinics were filtered out).
Output: data/dhaka_hospitals.csv — loaded by `python manage.py seed_demo`

    python data/build_dhaka_csv.py

Specialties are inferred conservatively:
  * national institutes / single-specialty hospitals from their name (e.g. "Cancer", "Heart", "Eye", "Shishu")
  * a short checked list of hospitals with an oncology (cancer) department
  * big multi-specialty / medical college hospitals -> all general specialties + emergency
  * every other hospital -> general physician only
Review and correct them in the admin panel.

Map data © OpenStreetMap contributors, available under the Open Database Licence (ODbL).
"""
import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from hospitals.locations import DHAKA_AREAS, haversine_km  # noqa: E402

GENERAL_SET = ["general-medicine", "general-surgery", "cardiology", "pulmonology", "gastroenterology", "neurology",
               "endocrinology", "ent", "orthopedics", "dermatology", "urology", "ophthalmology", "pediatrics", "gynecology"]

# Entries that are not hospitals, or duplicates of another entry (exact OSM names)
DROP = {
    "Atish diponkor sarak", "English", "Health Building", "jaitiyo jolatonko protiroth o niyotnron kendro", "OHCL", "RADDA",
    "Tooth Fairy", "TOWHID MEDICIN CORNER", "DigiLab", "Combind Care", "Square hospital Consultation and Diagnostic centre",
    "LabAid Limited (Diagnostic)", "Labaid Ltd Diagnostic savar branch", "Al Baraka Diagnostic Complex ltd",
    "Delta Dygonestic & Health Service", "Health Care Digital Diagnostic Center", "Aroggo niketon homio center",
    "Unani and Ayrbedic medical college and hospital", "Institute of Nuclear Medicine",
    "National Institute of Laboratory Medicine & Referral Centre", "Dhaka Central International Nursing College & Institute",
    "SAHIC", "Sorkari Bohi:Bivagio Dispensary", "Neuro ICU, IBN SINA HOSPITAL", "Al RAzi Hospital Building",
    "Al Razi Hospital (Ext)", "Mitford Hospital Kheya Ghat, Mitford Rd, Dhaka", "Asgar Ali Hospital , Dhaka",
    "PG Hospital Dhaka, Bus Stop, Shahbagh Rd, Dhaka", "Shahbagh P.G. Hospital",
    "National medical Institute of Cardiovascular Diseases &Hospital", "National Institute Of Traumtology & Orthopedic Rehabilitation",
    "Shahid Sohrawardy Medical College and Hospital", "Dhaka Shushu (Children) Hospital", "Mononiramoy", "Ad-din Hospital",
    "Ad-Din Medical College Hospital ~ MaghBazar", "Ibn Sina Hospital (head office)", "Ad-din Berrister Rafiq-ul- Haque hospital,Jurain",
    "Shaheed Ahsanullah General Hospital", "Medinova Medical Services", "Padakhep", "Labid hospital Dhanmondi",
    "BANGKOK HOSPITAL",  # an information office, not a hospital
    "Square Hospital",  # replaced by the cleaned entry below (same place)
}

# Clean display names (OSM name -> name shown in the portal)
RENAME = {
    "Institute of Post Graduates Medicine and Research": "Bangladesh Medical University Hospital (BSMMU / PG Hospital)",
    "Ahsania mission cancer hospital": "Ahsania Mission Cancer Hospital (Mirpur)",
    "Ali Asgar Hospital": "Asgar Ali Hospital",
    "IBN SINA HOSPITAL": "Ibn Sina Hospital, Dhanmondi",
    "Ad-Din Women's Medical college & Hospital": "Ad-din Women's Medical College Hospital",
    "Shaheed Suhrawardi Medical College Hospital": "Shaheed Suhrawardy Medical College Hospital",
    "National Heart Foundation, Heart Hospital": "National Heart Foundation Hospital",
    "Kurmitola General Hospital": "Kurmitola General Hospital",
    "GUK EYE HOSPITAL": "GUK Eye Hospital",
    "MARKS HOSPITAL": "Marks Hospital",
    "BANGKOK HOSPITAL": "Bangkok Hospital Office",
    "AMZ HOSPITAL LTD": "AMZ Hospital",
    "DR. AZMAL HOSPITAL LTD.": "Dr. Azmal Hospital",
    "AALOK HEALTHCARE": "Aalok Healthcare",
    "MONONIRAMOY Psychiatric Hospital": "Mononiramoy Psychiatric Hospital",
    "PROFESSOR DR T.ISLAM SHAMIM EYE HOSPITAL, New Road, Dhaka": "Prof. Dr. T. Islam Shamim Eye Hospital",
    "C R P": "CRP (Centre for the Rehabilitation of the Paralysed)",
    "CIty Hospital": "City Hospital",
    "popular hospital": "Popular Medical College Hospital",
    "Uttara Adhunik Medical College": "Uttara Adhunik Medical College Hospital",
}

# Important hospitals not (correctly) on the map, added by hand
ADD = [
    # Coordinates from the Wikipedia article (23°46′42″N 90°24′33″E), Mohakhali
    ["National Institute of Cancer Research & Hospital (NICRH)", 23.77833, 90.40917, "Mohakhali", "", 1, "", "https://nicrh.gov.bd/"],
    # OSM building in Uttara Sector 10 beside the "Ahsania Mission Cancer Hospital Mosque"
    ["Ahsania Mission Cancer & General Hospital (Uttara)", 23.88736, 90.39092, "Uttara", "", 1, "", ""],
    ["Square Hospital", 23.75303, 90.38171, "Panthapath", "", 1, "+8809610010616", "http://www.squarehospital.com/"],
]

# (regex on lower-case name, facility_type, specialties, emergency)
RULES = [
    (r"nicrh|national institute of cancer", "specialised", ["oncology"], True),
    (r"ahsania mission cancer", "specialised", ["oncology", "general-medicine", "general-surgery"], True),
    (r"head-neck cancer", "specialised", ["oncology", "ent"], False),
    (r"cancer", "specialised", ["oncology"], False),
    (r"burn", "specialised", ["general-surgery"], True),
    (r"heart|cardiac|cardiovascular", "specialised", ["cardiology"], True),
    (r"neuroscience|neurology|brain and mind", "specialised", ["neurology"], True),
    (r"kidney|urology|renal", "specialised", ["urology", "general-medicine"], False),
    (r"diseases of the chest|tuberculosis|\btb hospital", "specialised", ["pulmonology"], True),
    (r"traumatology|trauma|orthop|spine|paralys|rehabilitation|\bcrp\b", "specialised", ["orthopedics"], True),
    (r"mental|psychiatr", "specialised", ["psychiatry"], False),
    (r"gastro|liver", "specialised", ["gastroenterology"], False),
    (r"\bent\b", "specialised", ["ent"], False),
    (r"eye|ophthalm|chokkhu|faco|phaco|glaucoma", "specialised", ["ophthalmology"], False),
    (r"dermatology", "specialised", ["dermatology"], False),
    (r"shishu|child|paediatric|pediatric|neonatal", "specialised", ["pediatrics", "general-medicine"], True),
    (r"maternity|metarnity|ma o shishu|women and children|mother care", "specialised", ["gynecology", "pediatrics"], False),
    (r"birdem|diabet", "specialised", ["endocrinology", "general-medicine", "cardiology", "ophthalmology", "urology"], True),
    (r"hearing and speech", "specialised", ["ent", "pediatrics"], False),
]

ONCOLOGY = [r"evercare", r"\bsquare hospital", r"^united hospital", r"dhaka medical college hospital", r"bsmmu", r"\bdelta hospital\b"]

MAJOR = [r"medical college", r"evercare", r"\bsquare hospital", r"^united hospital", r"labaid specialized", r"ibn sina",
         r"bangladesh specialized hospital", r"asgar ali", r"green life", r"holy family", r"kurmitola", r"suhrawardy", r"mugda",
         r"mitford", r"kuwait bangladesh", r"combined military", r"bsmmu", r"^central hospital", r"universal medical",
         r"japan bangladesh friendship", r"\bbrb hospital", r"\bdelta hospital\b", r"american superspecialty", r"islami bank",
         r"al razi", r"farazy", r"labaid hospital|lab aid hospital"]
GOVT = r"govt|government|kurmitola|mugda|suhrawardy|mitford|kuwait|combined military|bsmmu|dhaka medical college|railway|national institute|nicrh"


def classify(name):
    n = name.lower()
    is_mc = "medical college" in n and "nursing" not in n
    for pattern, ftype, specs, er in RULES:
        if re.search(pattern, n) and not (is_mc and pattern not in (r"burn",)):
            specs = list(specs)
            if any(re.search(p, n) for p in ONCOLOGY):
                specs.append("oncology")
            return ftype, specs, er
    if any(re.search(p, n) for p in MAJOR):
        ftype = "medical_college" if (is_mc or "bsmmu" in n) else ("district" if re.search(GOVT, n) else "private")
        specs = list(GENERAL_SET)
        if any(re.search(p, n) for p in ONCOLOGY):
            specs.append("oncology")
        return ftype, specs, True
    if re.search(r"health cent|shasto|shastho|sastho|swasthoseba|shasthoseba|kendr|health care|healthcare|medical cent|dispensary|clinic|nursing home", n):
        return "clinic", ["general-medicine"], False
    return "private", ["general-medicine"], False


def area_for(lat, lon):
    return min(DHAKA_AREAS, key=lambda a: haversine_km(lat, lon, *DHAKA_AREAS[a]))


def clean(name):
    name = RENAME.get(name, name)
    # strip trailing address fragments OSM contributors sometimes put in the name
    name = re.split(r",\s*(?:General hospital|Government hospital|Specialized hospital|Hospital,|[A-Z][a-z]+ R(?:oa)?d|Dhaka\b|Keraniganj\b|Babubazar|Mazed|Nazimuddin|Hussaini|Fattah|Panthapath|Green R|Poribagh|Corner|Molla|Dhaka - Mawa|Chowrasta|Shuvadda|Jurain|Zia Nagar|Aganagar|South Jatrabari|Islampur)", name)[0]
    name = re.sub(r"\s+", " ", name).strip(" ,;")
    if name.isupper() and len(name) > 5:
        name = name.title()
    return name.replace(";", " / ")


def main():
    raw = json.loads((ROOT / "data" / "dhaka_osm_raw.json").read_text(encoding="utf-8"))
    rows = []
    for name, lat, lon, suburb, district, er, phone, web in [r for r in raw if r[0] not in DROP] + ADD:
        display = clean(name)
        ftype, specs, rule_er = classify(display)
        district = district or "Dhaka"
        area = area_for(lat, lon) if district == "Dhaka" else (suburb or "Tongi")
        rows.append({
            "name": display, "facility_type": ftype, "division": "Dhaka", "district": district, "upazila": area,
            "address": ", ".join(x for x in [suburb, area] if x) if suburb and suburb.lower() != area.lower() else area,
            "phone": (phone or "").split(",")[0].split(";")[0].strip(), "latitude": f"{lat:.5f}", "longitude": f"{lon:.5f}",
            "emergency": "yes" if (er or rule_er) else "no", "specialties": ";".join(dict.fromkeys(specs)),
            "dghs_code": "", "website": web or "", "is_demo": "no",
        })
    rows.sort(key=lambda r: (r["upazila"], r["name"]))
    out = ROOT / "data" / "dhaka_hospitals.csv"
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    onc = [r["name"] for r in rows if "oncology" in r["specialties"]]
    print(f"{len(rows)} hospitals -> {out}")
    print(f"{sum(r['emergency'] == 'yes' for r in rows)} with emergency; oncology: {onc}")


if __name__ == "__main__":
    main()
