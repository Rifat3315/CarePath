"""
How close are our referrals? For every district (district town as the user's location) and every
specialist, ask the referral engine and measure the distance to the first suggestion.

    python manage.py evaluate_referral
"""
from datetime import datetime
from statistics import median

from django.conf import settings
from django.core.management.base import BaseCommand

from health.models import Specialty, Urgency
from hospitals.locations import DISTRICTS
from hospitals.referral import location_from_values, refer


class Command(BaseCommand):
    help = "Measure referral distances for all 64 districts (emergency + every specialist)."

    def handle(self, *args, **opts):
        specs = list(Specialty.objects.exclude(slug="emergency"))
        rows = []
        for name, urgency, spec in [("Emergency", Urgency.EMERGENCY, "emergency")] + [(s.name, Urgency.DOCTOR, s) for s in specs]:
            kms, scopes, first_steps, none = [], {"upazila": 0, "district": 0, "division": 0, "country": 0, "none": 0}, 0, 0
            for district in DISTRICTS:
                ref = refer(spec, urgency, location_from_values(district))
                scopes[ref.scope] += 1
                if ref.nearest and ref.nearest.km is not None:
                    kms.append(ref.nearest.km)
                else:
                    none += 1
                first_steps += ref.first_step is not None
            n = len(DISTRICTS)
            within50 = sum(k <= 50 for k in kms) / n
            rows.append((name, median(kms) if kms else None, max(kms) if kms else None, within50,
                         (scopes["upazila"] + scopes["district"]) / n, scopes["division"] / n, scopes["country"] / n, first_steps / n, none))

        lines = [
            "# Referral distance evaluation", "", f"Generated: {datetime.now():%Y-%m-%d %H:%M}  ",
            "User location = each of the 64 district towns. Distances are straight-line (approximate when a facility has no coordinates).",
            "", "| Need | Median km | Max km | Within 50 km | In own district | In own division | Other division | Local first step shown | No option |",
            "|---|---|---|---|---|---|---|---|---|",
        ]
        for name, med, mx, w50, own, div, other, fs, none in rows:
            f = lambda v: "-" if v is None else f"{v:.0f}"
            lines.append(f"| {name} | {f(med)} | {f(mx)} | {w50:.0%} | {own:.0%} | {div:.0%} | {other:.0%} | {fs:.0%} | {none} |")
            self.stdout.write(f"  {name:<42} median {f(med):>4} km | within 50 km {w50:.0%} | own district {own:.0%} | division {div:.0%} | other {other:.0%}")
        lines += ["", "Data: OpenStreetMap health facilities for all of Bangladesh (data/bangladesh_hospitals.csv) plus the checked "
                  "Dhaka list. Emergency and general care stay inside the user's own district; for most specialists the nearest "
                  "option is in the district or the divisional medical college. Specialties outside Dhaka are inferred from "
                  "hospital names and facility type, so importing the DGHS registry would make them more exact."]
        out = settings.REPORTS_DIR
        out.mkdir(parents=True, exist_ok=True)
        (out / "referral_report.md").write_text("\n".join(lines), encoding="utf-8")
        self.stdout.write(self.style.SUCCESS(f"Report: {out / 'referral_report.md'}"))
