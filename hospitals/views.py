from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from core.i18n import tr
from health.models import Specialty

from .locations import DHAKA_AREAS, DIVISIONS, districts_by_division
from .models import Hospital
from .referral import get_user_location, location_from_values, nearest, save_user_location


def location_context():
    """Districts grouped by division + Dhaka areas, for the location picker."""
    return {"districts_by_division": districts_by_division(), "dhaka_areas": sorted(DHAKA_AREAS)}


@require_POST
def set_location(request):
    p = request.POST
    loc = location_from_values(p.get("district"), p.get("area"), p.get("lat"), p.get("lng"))
    nxt = p.get("next") or "hospitals:list"
    if not url_has_allowed_host_and_scheme(nxt, allowed_hosts={request.get_host()}):
        nxt = "hospitals:list"
    if loc is None:
        messages.error(request, tr("Please choose your district."))
    else:
        save_user_location(request, loc)
        messages.success(request, tr("Location set to {place}. The nearest hospitals are shown first.").format(place=loc.label()))
    return redirect(nxt)


def hospital_list(request):
    g = request.GET
    qs = Hospital.objects.filter(is_active=True).prefetch_related("specialties")
    specialty, division, district = g.get("specialty", ""), g.get("division", ""), g.get("district_filter", "")
    q = g.get("q", "").strip()
    emergency = g.get("emergency") == "1"
    if specialty and specialty != "emergency":
        qs = qs.filter(specialties__slug=specialty)
    if specialty == "emergency" or emergency:
        qs = qs.filter(has_emergency=True)
    if division:
        qs = qs.filter(division=division)
    if district:
        qs = qs.filter(district=district)
    if q:
        qs = qs.filter(Q(name__icontains=q) | Q(area__icontains=q) | Q(upazila__icontains=q)
                       | Q(district__icontains=q) | Q(address__icontains=q))
    hospitals = list(qs.distinct())

    loc = get_user_location(request)
    if loc:  # nearest first, with distance
        options = nearest(hospitals, loc, limit=len(hospitals))
        for o in options:
            o.hospital.km, o.hospital.km_approx, o.hospital.show_km = o.km, o.approximate, o.show_km
        hospitals = [o.hospital for o in options]
    else:  # bigger hospitals first
        hospitals.sort(key=lambda h: (-h.level, h.district, h.name))

    ctx = {
        "hospitals": hospitals[:60], "total": len(hospitals), "loc": loc,
        "specialties": Specialty.objects.exclude(slug="emergency"), "specialty": specialty,
        "divisions": DIVISIONS, "division": division, "district_filter": district,
        "q": q, "emergency": emergency, "selected_specialty": Specialty.objects.filter(slug=specialty).first(),
        **location_context(),
    }
    template = "hospitals/_results.html" if request.headers.get("HX-Request") else "hospitals/hospital_list.html"
    return render(request, template, ctx)


def hospital_detail(request, slug):
    hospital = get_object_or_404(Hospital.objects.prefetch_related("specialties"), slug=slug, is_active=True)
    loc = get_user_location(request)
    km = hospital.distance_km(*loc.point()) if loc else None
    approx = not (loc and loc.exact and hospital.has_location)
    if km is not None and approx and km < 10:  # both points are only district towns: no useful distance
        km = None
    return render(request, "hospitals/hospital_detail.html", {"hospital": hospital, "loc": loc, "km": km, "approx": approx})
