"""
Bangladesh locations and distance.

The portal covers hospitals in all 64 districts of Bangladesh.
  * A user picks their district (grouped by division). Inside Dhaka they can also pick their area
    (e.g. Uttara, Mirpur), or share GPS.
  * Distances are measured from GPS if shared, else from the Dhaka area centre, else from the district town.
District and area points are APPROXIMATE centre points.
"""
import re
from math import asin, cos, radians, sin, sqrt

DIVISIONS = ["Barishal", "Chattogram", "Dhaka", "Khulna", "Mymensingh", "Rajshahi", "Rangpur", "Sylhet"]

# district: (division, lat, lng)
DISTRICTS = {
    # Dhaka division
    "Dhaka": ("Dhaka", 23.8103, 90.4125), "Faridpur": ("Dhaka", 23.6070, 89.8429), "Gazipur": ("Dhaka", 23.9999, 90.4203),
    "Gopalganj": ("Dhaka", 23.0050, 89.8266), "Kishoreganj": ("Dhaka", 24.4449, 90.7766), "Madaripur": ("Dhaka", 23.1641, 90.1897),
    "Manikganj": ("Dhaka", 23.8644, 90.0047), "Munshiganj": ("Dhaka", 23.5422, 90.5305), "Narayanganj": ("Dhaka", 23.6238, 90.5000),
    "Narsingdi": ("Dhaka", 23.9322, 90.7154), "Rajbari": ("Dhaka", 23.7574, 89.6440), "Shariatpur": ("Dhaka", 23.2423, 90.4348),
    "Tangail": ("Dhaka", 24.2513, 89.9167),
    # Chattogram division
    "Bandarban": ("Chattogram", 22.1953, 92.2184), "Brahmanbaria": ("Chattogram", 23.9571, 91.1119), "Chandpur": ("Chattogram", 23.2333, 90.6713),
    "Chattogram": ("Chattogram", 22.3569, 91.7832), "Cox's Bazar": ("Chattogram", 21.4272, 92.0058), "Cumilla": ("Chattogram", 23.4607, 91.1809),
    "Feni": ("Chattogram", 23.0159, 91.3976), "Khagrachhari": ("Chattogram", 23.1193, 91.9847), "Lakshmipur": ("Chattogram", 22.9447, 90.8282),
    "Noakhali": ("Chattogram", 22.8696, 91.0995), "Rangamati": ("Chattogram", 22.6574, 92.1733),
    # Rajshahi division
    "Bogura": ("Rajshahi", 24.8465, 89.3773), "Chapainawabganj": ("Rajshahi", 24.5965, 88.2776), "Joypurhat": ("Rajshahi", 25.0968, 89.0227),
    "Naogaon": ("Rajshahi", 24.7936, 88.9318), "Natore": ("Rajshahi", 24.4206, 89.0003), "Pabna": ("Rajshahi", 24.0064, 89.2372),
    "Rajshahi": ("Rajshahi", 24.3745, 88.6042), "Sirajganj": ("Rajshahi", 24.4534, 89.7007),
    # Khulna division
    "Bagerhat": ("Khulna", 22.6516, 89.7859), "Chuadanga": ("Khulna", 23.6402, 88.8418), "Jashore": ("Khulna", 23.1664, 89.2081),
    "Jhenaidah": ("Khulna", 23.5450, 89.1726), "Khulna": ("Khulna", 22.8456, 89.5403), "Kushtia": ("Khulna", 23.9013, 89.1204),
    "Magura": ("Khulna", 23.4873, 89.4199), "Meherpur": ("Khulna", 23.7622, 88.6318), "Narail": ("Khulna", 23.1725, 89.5127),
    "Satkhira": ("Khulna", 22.7185, 89.0705),
    # Barishal division
    "Barguna": ("Barishal", 22.1590, 90.1255), "Barishal": ("Barishal", 22.7010, 90.3535), "Bhola": ("Barishal", 22.6859, 90.6482),
    "Jhalokathi": ("Barishal", 22.6406, 90.1987), "Patuakhali": ("Barishal", 22.3596, 90.3299), "Pirojpur": ("Barishal", 22.5841, 89.9720),
    # Sylhet division
    "Habiganj": ("Sylhet", 24.3749, 91.4155), "Moulvibazar": ("Sylhet", 24.4829, 91.7774), "Sunamganj": ("Sylhet", 25.0658, 91.3950),
    "Sylhet": ("Sylhet", 24.8949, 91.8687),
    # Rangpur division
    "Dinajpur": ("Rangpur", 25.6217, 88.6354), "Gaibandha": ("Rangpur", 25.3288, 89.5280), "Kurigram": ("Rangpur", 25.8054, 89.6362),
    "Lalmonirhat": ("Rangpur", 25.9923, 89.2847), "Nilphamari": ("Rangpur", 25.9310, 88.8560), "Panchagarh": ("Rangpur", 26.3411, 88.5542),
    "Rangpur": ("Rangpur", 25.7439, 89.2752), "Thakurgaon": ("Rangpur", 26.0337, 88.4617),
    # Mymensingh division
    "Jamalpur": ("Mymensingh", 24.9375, 89.9378), "Mymensingh": ("Mymensingh", 24.7471, 90.4203), "Netrokona": ("Mymensingh", 24.8709, 90.7279),
    "Sherpur": ("Mymensingh", 25.0205, 90.0153),
}

# Old / alternative spellings found in government and other datasets
ALIASES = {
    "chittagong": "Chattogram", "comilla": "Cumilla", "bogra": "Bogura", "jessore": "Jashore", "barisal": "Barishal",
    "chapai nawabganj": "Chapainawabganj", "nawabganj": "Chapainawabganj", "chapai": "Chapainawabganj",
    "jhalakati": "Jhalokathi", "jhalokati": "Jhalokathi", "maulvibazar": "Moulvibazar", "moulvi bazar": "Moulvibazar",
    "coxs bazar": "Cox's Bazar", "cox's bazar": "Cox's Bazar", "coxsbazar": "Cox's Bazar", "khagrachari": "Khagrachhari",
    "netrakona": "Netrokona", "brahmmanbaria": "Brahmanbaria", "laxmipur": "Lakshmipur", "lakshmipur": "Lakshmipur",
    "panchagar": "Panchagarh", "kishorganj": "Kishoreganj", "narshingdi": "Narsingdi", "joypurhat": "Joypurhat", "jaipurhat": "Joypurhat",
    "nowgaon": "Naogaon", "naogaon": "Naogaon",
}

DISTRICT_CHOICES = [(d, d) for d in sorted(DISTRICTS)]
DIVISION_CHOICES = [(d, d) for d in DIVISIONS]


# Area / thana: (latitude, longitude) of its approximate centre
DHAKA_AREAS = {
    "Uttara": (23.8740, 90.3960), "Airport": (23.8510, 90.4080), "Dakshinkhan": (23.8580, 90.4290), "Uttarkhan": (23.8720, 90.4400),
    "Turag": (23.8880, 90.3650), "Khilkhet": (23.8300, 90.4200), "Nikunja": (23.8330, 90.4170), "Bashundhara": (23.8193, 90.4526),
    "Baridhara": (23.8000, 90.4210), "Gulshan": (23.7925, 90.4140), "Banani": (23.7937, 90.4040), "Cantonment": (23.8220, 90.3990),
    "Mirpur": (23.8069, 90.3687), "Pallabi": (23.8256, 90.3660), "Kafrul": (23.7900, 90.3850), "Shah Ali": (23.8000, 90.3530),
    "Rupnagar": (23.8200, 90.3540), "Badda": (23.7806, 90.4259), "Rampura": (23.7612, 90.4209), "Aftabnagar": (23.7680, 90.4440),
    "Banasree": (23.7630, 90.4340), "Khilgaon": (23.7514, 90.4270), "Malibagh": (23.7480, 90.4130), "Mogbazar": (23.7490, 90.4040),
    "Mohakhali": (23.7780, 90.4040), "Tejgaon": (23.7600, 90.3990), "Farmgate": (23.7570, 90.3880), "Panthapath": (23.7510, 90.3860),
    "Kawran Bazar": (23.7510, 90.3930), "Dhanmondi": (23.7461, 90.3742), "Kalabagan": (23.7450, 90.3830), "New Market": (23.7330, 90.3850),
    "Mohammadpur": (23.7662, 90.3589), "Adabor": (23.7730, 90.3560), "Shyamoli": (23.7746, 90.3655), "Kallyanpur": (23.7810, 90.3600),
    "Agargaon": (23.7780, 90.3770), "Sher-e-Bangla Nagar": (23.7700, 90.3760), "Shahbag": (23.7380, 90.3950), "Ramna": (23.7390, 90.4020),
    "Motijheel": (23.7330, 90.4172), "Paltan": (23.7340, 90.4120), "Shantinagar": (23.7400, 90.4150), "Mugda": (23.7300, 90.4320),
    "Sabujbagh": (23.7380, 90.4330), "Jatrabari": (23.7104, 90.4342), "Demra": (23.7160, 90.4880), "Shyampur": (23.6950, 90.4400),
    "Kadamtali": (23.6960, 90.4250), "Sutrapur": (23.7090, 90.4150), "Wari": (23.7180, 90.4190), "Kotwali": (23.7090, 90.4050),
    "Lalbagh": (23.7190, 90.3880), "Chawkbazar": (23.7160, 90.3970), "Bangshal": (23.7170, 90.4060), "Hazaribagh": (23.7340, 90.3650),
    "Kamrangirchar": (23.7150, 90.3700), "Keraniganj": (23.6980, 90.3450), "Savar": (23.8583, 90.2667), "Tongi": (23.8930, 90.4050),
}

AREA_CHOICES = [(a, a) for a in sorted(DHAKA_AREAS)]


def normalise_district(name):
    """'Chittagong' / 'Comilla District' -> 'Chattogram' / 'Cumilla'. None if not a district."""
    if not name:
        return None
    key = re.sub(r"\s+", " ", str(name).replace("\u2019", "'").strip().lower())
    key = re.sub(r"\b(district|zila|zilla)\b", "", key).strip()
    if key in ALIASES:
        return ALIASES[key]
    for d in DISTRICTS:
        if d.lower() == key or d.lower().replace("'", "") == key.replace("'", ""):
            return d
    return None


def division_of(district):
    d = normalise_district(district)
    return DISTRICTS[d][0] if d else None


def district_point(district):
    d = normalise_district(district)
    return (DISTRICTS[d][1], DISTRICTS[d][2]) if d else None


def districts_by_division():
    return {div: sorted(d for d, v in DISTRICTS.items() if v[0] == div) for div in DIVISIONS}


def haversine_km(lat1, lng1, lat2, lng2):
    """Straight-line (great-circle) distance between two points on Earth, in km."""
    lat1, lng1, lat2, lng2 = map(radians, (lat1, lng1, lat2, lng2))
    a = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lng2 - lng1) / 2) ** 2
    return 6371 * 2 * asin(sqrt(a))


def match_dhaka_area(text):
    """'Uttara sector 10' -> 'Uttara'. Returns the area name, or None if no area is mentioned."""
    if not text:
        return None
    t = text.lower()
    for name in sorted(DHAKA_AREAS, key=len, reverse=True):  # longest first: 'Shah Ali' before 'Ali'
        if name.lower() in t or name.lower().replace("-", " ") in t:
            return name
    return None


def nearest_dhaka_area(lat, lng):
    """The area whose centre is closest to a GPS point."""
    return min(DHAKA_AREAS, key=lambda a: haversine_km(lat, lng, *DHAKA_AREAS[a]))


def nearest_district(lat, lng):
    """The district whose town is closest to a GPS point."""
    return min(DISTRICTS, key=lambda d: haversine_km(lat, lng, DISTRICTS[d][1], DISTRICTS[d][2]))
