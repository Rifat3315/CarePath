"""
Hospital referral for all of Bangladesh: show the NEAREST suitable hospitals, never a far one by default.

Steps:
  1. Know where the user is: their district (and, inside Dhaka, their area) or their GPS location.
  2. Pick the hospitals that fit the symptom-check result:
       Emergency  -> hospitals with an emergency department (plus "call 999")
       Mild / GP  -> hospitals with a general physician (health complex, district hospital ...)
       Specialist -> follows Bangladesh's referral pyramid:
                     own district  ->  own division (medical college first)  ->  rest of the country
  3. Measure the straight-line distance to each (haversine formula) and show the nearest 3.
  4. If the specialist is outside the user's district (or far away), also show a local "first step"
     (district hospital / health complex): a local doctor can examine and refer.
  5. Mark a hospital as a "Specialised centre" when that specialty is its main focus
     (e.g. a cancer hospital for an oncology referral).
"""
from __future__ import annotations

from dataclasses import dataclass, field

from core.i18n import area as area_name
from core.i18n import loc as localised
from core.i18n import tr
from health.models import Urgency

from .locations import (DHAKA_AREAS, district_point, division_of, match_dhaka_area, nearest_dhaka_area,
                        nearest_district, normalise_district)
from .models import Hospital

GENERAL = "general-medicine"
FAR_KM = 50
SESSION_KEY = "user_location"


# ---------------------------------------------------------------------------
# Where is the user?
# ---------------------------------------------------------------------------
@dataclass
class UserLocation:
    district: str             # one of the 64 districts
    area: str = ""            # Dhaka area (only when district is Dhaka)
    lat: float | None = None  # GPS, when the user shared it
    lng: float | None = None

    @property
    def exact(self):
        return self.lat is not None and self.lng is not None

    @property
    def fine(self):
        """Precise enough to rank by real distance (GPS or a Dhaka area)."""
        return self.exact or bool(self.area)

    @property
    def division(self):
        return division_of(self.district)

    def point(self):
        """GPS if we have it, else the Dhaka area centre, else the district town."""
        if self.exact:
            return self.lat, self.lng
        if self.area:
            return DHAKA_AREAS[self.area]
        return district_point(self.district)

    def label(self):
        """'your location', 'Uttara, Dhaka' or 'Bogura' (in the chosen language)."""
        if self.exact:
            return tr("your location")
        if self.area:
            return f"{area_name(self.area)}, {area_name(self.district)}"
        return area_name(self.district)

    def as_dict(self):
        return {"district": self.district, "area": self.area, "lat": self.lat, "lng": self.lng}


def _float(v):
    try:
        f = float(v)
        return f if -180 <= f <= 180 else None
    except (TypeError, ValueError):
        return None


def location_from_values(district=None, area=None, lat=None, lng=None):
    """Build a location from a form / session. Returns None if we cannot tell where the user is."""
    lat, lng = _float(lat), _float(lng)
    d = normalise_district(district)
    dhaka_area = match_dhaka_area(area)
    if not d and dhaka_area:  # older saved locations only had a Dhaka area
        d = "Dhaka"
    if not d and lat is not None and lng is not None:
        d = nearest_district(lat, lng)
    if not d:
        return None
    if d != "Dhaka":
        dhaka_area = None
    elif not dhaka_area and lat is not None and lng is not None:
        dhaka_area = nearest_dhaka_area(lat, lng)
    return UserLocation(d, dhaka_area or "", lat, lng)


def get_user_location(request):
    """Order: this request's ?district&area / ?lat&lng -> saved in the session -> the user's account."""
    g = request.GET
    loc = location_from_values(g.get("district"), g.get("area"), g.get("lat"), g.get("lng"))
    if loc:
        return loc
    saved = request.session.get(SESSION_KEY)
    if saved:
        loc = location_from_values(saved.get("district"), saved.get("area"), saved.get("lat"), saved.get("lng"))
        if loc:
            return loc
    user = getattr(request, "user", None)
    if user is not None and user.is_authenticated and (user.district or user.area):
        return location_from_values(user.district, user.area)
    return None


def save_user_location(request, loc: UserLocation):
    request.session[SESSION_KEY] = loc.as_dict()
    user = request.user
    if user.is_authenticated and (user.district != loc.district or user.area != loc.area):
        user.district, user.area = loc.district, loc.area
        user.save(update_fields=["district", "area"])


# ---------------------------------------------------------------------------
# Referral
# ---------------------------------------------------------------------------
@dataclass
class Option:
    hospital: Hospital
    km: float | None
    approximate: bool = True   # True when either point is only a district/area centre
    note: str = ""

    @property
    def far(self):
        return self.km is not None and self.km > FAR_KM

    @property
    def show_km(self):
        """Hide a meaningless '~0 km' when both points are only district-town approximations."""
        return self.km is not None and (not self.approximate or self.km >= 10)


@dataclass
class Referral:
    location: UserLocation
    urgency: str
    specialty: object = None
    options: list = field(default_factory=list)
    first_step: Option | None = None   # local general care when the specialist is far
    scope: str = "district"            # district | division | country | none
    message: str = ""

    @property
    def nearest(self):
        return self.options[0] if self.options else None


def nearest(hospitals, loc: UserLocation, limit=3, key=None):
    """Sort hospitals by distance from the user and keep the closest `limit`."""
    lat, lng = loc.point()
    options = [Option(h, h.distance_km(lat, lng), approximate=not (loc.exact and h.has_location)) for h in hospitals]
    # hospitals without any point go last; when distances tie, prefer the bigger hospital
    options.sort(key=key or (lambda o: (o.km is None, o.km or 0, -o.hospital.level)))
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

    # 1. Emergency: nearest emergency departments anywhere
    if urgency == Urgency.EMERGENCY or slug == "emergency":
        ref.options = nearest(_hospitals().filter(has_emergency=True), loc, limit)
        ref.scope = _scope(ref.options, loc)
        ref.message = tr("Go to the nearest emergency department now, or call 999.")
        return ref

    # 2. Mild or general physician: nearest general care
    if urgency == Urgency.MILD or slug == GENERAL:
        ref.options = nearest(_hospitals().filter(specialties__slug=GENERAL).distinct(), loc, limit)
        ref.scope = _scope(ref.options, loc)
        ref.message = tr("If it does not improve, see a general physician at one of these nearby hospitals."
                         if urgency == Urgency.MILD else "A general physician near you is the right first step.")
        return ref

    # 3. Specialist: own district -> own division -> rest of the country
    name = localised(specialty, "name") if hasattr(specialty, "name") else slug
    with_specialist = _hospitals().filter(specialties__slug=slug).distinct()
    in_district = with_specialist.filter(district=loc.district)
    in_division = with_specialist.filter(division=loc.division).exclude(district=loc.district)
    if in_district.exists():
        ref.options = nearest(in_district, loc, limit)
        ref.scope = "district"
        ref.message = tr("The nearest hospitals with this specialist ({name}) to {place}:").format(name=name, place=loc.label())
    elif in_division.exists():
        # medical college hospitals first, then the nearest
        ref.options = nearest(in_division, loc, limit, key=lambda o: (-o.hospital.level, o.km or 0))
        ref.scope = "division"
        ref.message = tr("No {name} is listed in {district}. The nearest option is in {division} division.").format(
            name=name, district=area_name(loc.district), division=area_name(loc.division))
    else:
        ref.options = nearest(with_specialist, loc, limit)
        ref.scope = "country" if ref.options else "none"
        if ref.options:
            ref.message = tr("No {name} is listed in {division} division. These are the nearest we know of.").format(
                name=name, division=area_name(loc.division))
        else:
            ref.options = nearest(_hospitals().filter(specialties__slug=GENERAL).distinct(), loc, limit)
            ref.message = tr("No {name} is listed yet. Start with a general physician near you; they can refer you.").format(name=name)

    for o in ref.options:
        if is_specialised_centre(o.hospital, slug):
            o.note = "Specialised centre"

    # Specialist outside the district or far away: also show local general care as a first step
    if ref.scope != "district" or (ref.nearest and ref.nearest.far):
        local = _hospitals().filter(specialties__slug=GENERAL, district=loc.district).distinct()
        local_options = nearest(local, loc, 5, key=lambda o: (-o.hospital.level, o.km or 0))
        if local_options:
            ref.first_step = local_options[0]
    return ref


def _scope(options, loc):
    if not options:
        return "none"
    h = options[0].hospital
    if h.district == loc.district:
        return "district"
    return "division" if h.division == loc.division else "country"
