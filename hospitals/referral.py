"""
Hospital referral for Dhaka: show the NEAREST suitable hospitals.

Steps:
  1. Know where the user is: a Dhaka area they picked (e.g. Uttara) or their GPS location.
  2. Pick the hospitals that fit the result:
       Emergency  -> hospitals with an emergency department
       Mild / GP  -> hospitals with a general physician (Medicine)
       Specialist -> hospitals with that specialist (if none: general physician instead)
  3. Measure the straight-line distance to each (haversine formula) and show the nearest 3.
  4. Mark a hospital as a "Specialised centre" when that specialty is its main focus
     (e.g. a cancer hospital for an oncology referral).
"""
from __future__ import annotations

from dataclasses import dataclass, field

from health.models import Urgency

from .locations import DHAKA_AREAS, match_dhaka_area, nearest_dhaka_area
from .models import Hospital

GENERAL = "general-medicine"
SESSION_KEY = "user_location"


# ---------------------------------------------------------------------------
# Where is the user?
# ---------------------------------------------------------------------------
@dataclass
class UserLocation:
    area: str                 # one of DHAKA_AREAS
    lat: float | None = None  # GPS, when the user shared it
    lng: float | None = None

    @property
    def exact(self):
        return self.lat is not None and self.lng is not None

    def point(self):
        """GPS if we have it, otherwise the centre of the chosen area."""
        return (self.lat, self.lng) if self.exact else DHAKA_AREAS[self.area]

    def label(self):
        return f"your location (near {self.area})" if self.exact else self.area

    def as_dict(self):
        return {"area": self.area, "lat": self.lat, "lng": self.lng}


def _float(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def location_from_values(area=None, lat=None, lng=None):
    """Build a location from a form / session. Returns None if we cannot tell where the user is."""
    lat, lng = _float(lat), _float(lng)
    name = match_dhaka_area(area)
    if name is None and lat is not None and lng is not None:
        name = nearest_dhaka_area(lat, lng)
    return UserLocation(name, lat, lng) if name else None


def get_user_location(request):
    """Order: this request's ?area / ?lat&lng -> saved in the session -> the user's account."""
    loc = location_from_values(request.GET.get("area"), request.GET.get("lat"), request.GET.get("lng"))
    if loc:
        return loc
    saved = request.session.get(SESSION_KEY)
    if saved:
        loc = location_from_values(**saved)
        if loc:
            return loc
    user = getattr(request, "user", None)
    if user is not None and user.is_authenticated and user.area:
        return location_from_values(user.area)
    return None


def save_user_location(request, loc: UserLocation):
    request.session[SESSION_KEY] = loc.as_dict()
    user = request.user
    if user.is_authenticated and user.area != loc.area:
        user.area = loc.area
        user.save(update_fields=["area"])


# ---------------------------------------------------------------------------
# Referral
# ---------------------------------------------------------------------------
@dataclass
class Option:
    hospital: Hospital
    km: float | None
    note: str = ""


@dataclass
class Referral:
    location: UserLocation
    urgency: str
    specialty: object = None
    options: list = field(default_factory=list)
    message: str = ""
    message_bn: str = ""

    @property
    def nearest(self):
        return self.options[0] if self.options else None


def nearest(hospitals, loc: UserLocation, limit=3):
    """Sort hospitals by distance from the user and keep the closest `limit`."""
    lat, lng = loc.point()
    options = [Option(h, h.distance_km(lat, lng)) for h in hospitals]
    options.sort(key=lambda o: (o.km is None, o.km or 0))  # hospitals without a map point go last
    return options[:limit]


def is_specialised_centre(hospital, slug):
    """True when the hospital is a specialised institute whose main focus is this specialty."""
    if hospital.facility_type != Hospital.FacilityType.SPECIALISED:
        return False
    focus = [s.slug for s in hospital.specialties.all() if s.slug not in {GENERAL, "general-surgery", "emergency"}]
    return slug in focus and len(focus) <= 2


def _hospitals():
    return Hospital.objects.filter(is_active=True).prefetch_related("specialties")


def refer(specialty, urgency, loc: UserLocation | None, limit=3) -> Referral | None:
    if loc is None:
        return None
    slug = getattr(specialty, "slug", specialty) or GENERAL
    ref = Referral(location=loc, urgency=urgency, specialty=specialty)

    # 1. Emergency: nearest emergency departments
    if urgency == Urgency.EMERGENCY or slug == "emergency":
        ref.options = nearest(_hospitals().filter(has_emergency=True), loc, limit)
        ref.message = "Go to the nearest emergency department now, or call 999."
        ref.message_bn = "এখনই নিকটস্থ জরুরি বিভাগে যান অথবা ৯৯৯-এ কল করুন।"
        return ref

    # 2. Mild or general physician
    if urgency == Urgency.MILD or slug == GENERAL:
        ref.options = nearest(_hospitals().filter(specialties__slug=GENERAL).distinct(), loc, limit)
        if urgency == Urgency.MILD:
            ref.message = "If it does not improve, see a general physician at one of these nearby hospitals."
            ref.message_bn = "না কমলে কাছের এই হাসপাতালগুলোর একটিতে মেডিসিন বিশেষজ্ঞ দেখান।"
        else:
            ref.message = "A general physician near you is the right first step."
            ref.message_bn = "প্রথম ধাপ হিসেবে কাছের একজন মেডিসিন বিশেষজ্ঞ দেখান।"
        return ref

    # 3. Specialist
    name = getattr(specialty, "name", slug)
    name_bn = getattr(specialty, "name_bn", "") or "বিশেষজ্ঞ"
    ref.options = nearest(_hospitals().filter(specialties__slug=slug).distinct(), loc, limit)
    if ref.options:
        article = "an" if name[:1].lower() in "aeiou" else "a"
        ref.message = f"The nearest hospitals with {article} {name} to {loc.label()}:"
        ref.message_bn = f"আপনার কাছের যেসব হাসপাতালে {name_bn} আছেন:"
        for o in ref.options:
            if is_specialised_centre(o.hospital, slug):
                o.note = "Specialised centre"
    else:
        ref.options = nearest(_hospitals().filter(specialties__slug=GENERAL).distinct(), loc, limit)
        ref.message = f"No {name} is listed yet. Start with a general physician near you; they can refer you."
        ref.message_bn = "এখনো কোনো তালিকাভুক্ত বিশেষজ্ঞ নেই। প্রথমে কাছের মেডিসিন বিশেষজ্ঞ দেখান।"
    return ref
