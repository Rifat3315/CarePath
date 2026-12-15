from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from core.i18n import area, tr

from health.models import Specialty

from .locations import DHAKA_AREAS
from .models import Hospital
from .referral import get_user_location, location_from_values, nearest, save_user_location


def location_context():
    """Area list for the location picker."""
    return {"dhaka_areas": sorted(DHAKA_AREAS)}


@require_POST
def set_location(request):
    loc = location_from_values(request.POST.get("area"), request.POST.get("lat"), request.POST.get("lng"))
    nxt = request.POST.get("next") or "hospitals:list"
    if not url_has_allowed_host_and_scheme(nxt, allowed_hosts={request.get_host()}):
        nxt = "hospitals:list"
    if loc is None:
        messages.error(request, tr("Please choose your area in Dhaka."))
    else:
        save_user_location(request, loc)
        messages.success(request, tr("Location set to {place}. The nearest hospitals are shown first.").format(place=tr("your location") if loc.exact else area(loc.area)))
    return redirect(nxt)


def hospital_list(request):
    qs = Hospital.objects.filter(is_active=True).prefetch_related("specialties")
    specialty = request.GET.get("specialty", "")
    area = request.GET.get("area_filter", "")
    q = request.GET.get("q", "").strip()
    emergency = request.GET.get("emergency") == "1"
    if specialty and specialty != "emergency":
        qs = qs.filter(specialties__slug=specialty)
    if specialty == "emergency" or emergency:
        qs = qs.filter(has_emergency=True)
    if area:
        qs = qs.filter(area=area)
    if q:
        qs = qs.filter(Q(name__icontains=q) | Q(area__icontains=q) | Q(address__icontains=q))
    hospitals = list(qs.distinct())

    loc = get_user_location(request)
    if loc:  # nearest first, with distance
        options = nearest(hospitals, loc, limit=len(hospitals))
        for o in options:
            o.hospital.km = o.km
        hospitals = [o.hospital for o in options]

    total = len(hospitals)
    ctx = {
        "hospitals": hospitals[:60], "total": total, "loc": loc,
        "specialties": Specialty.objects.exclude(slug="emergency"), "specialty": specialty,
        "areas": sorted(set(Hospital.objects.exclude(area="").values_list("area", flat=True))), "area_filter": area,
        "q": q, "emergency": emergency, "selected_specialty": Specialty.objects.filter(slug=specialty).first(),
        **location_context(),
    }
    template = "hospitals/_results.html" if request.headers.get("HX-Request") else "hospitals/hospital_list.html"
    return render(request, template, ctx)


def hospital_detail(request, slug):
    hospital = get_object_or_404(Hospital.objects.prefetch_related("specialties"), slug=slug, is_active=True)
    loc = get_user_location(request)
    km = hospital.distance_km(*loc.point()) if loc else None
    return render(request, "hospitals/hospital_detail.html", {"hospital": hospital, "loc": loc, "km": km})
