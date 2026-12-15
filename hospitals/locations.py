"""
Dhaka locations and distance.

The portal covers hospitals in Dhaka city (and the nearby Savar, Keraniganj and Tongi areas).
A user picks their area (e.g. Uttara, Mirpur) or shares GPS; distances are measured from there.
Area points are APPROXIMATE centre points of each area.
"""
from math import asin, cos, radians, sin, sqrt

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
