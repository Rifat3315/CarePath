from django.urls import reverse

from accounts.models import User
from core.tests.base import PortalTestCase
from health.models import Specialty, SymptomCheck, Urgency
from hospitals.locations import haversine_km, match_dhaka_area
from hospitals.models import Hospital
from hospitals.referral import location_from_values, refer


class DhakaReferralTest(PortalTestCase):
    """Small, controlled set of hospitals so the expected answer is obvious."""

    def setUp(self):
        Hospital.objects.all().delete()
        onc = Specialty.objects.get(slug="oncology")
        gen = Specialty.objects.get(slug="general-medicine")
        er = Specialty.objects.get(slug="emergency")

        def make(slug, name, lat, lng, ftype, specs, area, emergency=False):
            h = Hospital.objects.create(slug=slug, name=name, facility_type=ftype, area=area, address=area,
                                        latitude=lat, longitude=lng, has_emergency=emergency)
            h.specialties.set(specs)
            return h

        self.uttara_general = make("t-uttara-general", "Uttara General (test)", 23.872, 90.398, "private", [gen, onc, er], "Uttara", True)
        self.cancer_centre = make("t-uttara-cancer", "Uttara Cancer Centre (test)", 23.880, 90.390, "specialised", [onc], "Uttara")
        self.old_dhaka = make("t-old-dhaka", "Old Dhaka Oncology (test)", 23.716, 90.400, "private", [onc, gen, er], "Lalbagh", True)
        self.mirpur_clinic = make("t-mirpur", "Mirpur Clinic (test)", 23.807, 90.369, "clinic", [gen], "Mirpur")

    def test_area_text_is_matched(self):
        self.assertEqual(match_dhaka_area("Uttara sector 10"), "Uttara")
        self.assertEqual(match_dhaka_area("house 5, Shah Ali, Mirpur 10"), "Shah Ali")
        self.assertIsNone(match_dhaka_area("Atlantis"))

    def test_haversine_known_distance(self):
        # Uttara to Motijheel is roughly 15-16 km in a straight line
        self.assertAlmostEqual(haversine_km(23.8740, 90.3960, 23.7330, 90.4172), 15.8, delta=1)

    def test_cancer_patient_in_uttara_gets_nearest_first_with_distance(self):
        loc = location_from_values("Uttara sector 10")
        r = refer(Specialty.objects.get(slug="oncology"), Urgency.DOCTOR, loc)
        names = [o.hospital.name for o in r.options]
        self.assertEqual(names[-1], "Old Dhaka Oncology (test)")          # farthest last
        self.assertEqual(set(names[:2]), {"Uttara General (test)", "Uttara Cancer Centre (test)"})
        kms = [o.km for o in r.options]
        self.assertEqual(kms, sorted(kms))
        centre = next(o for o in r.options if o.hospital == self.cancer_centre)
        self.assertEqual(centre.note, "Specialised centre")

    def test_emergency_shows_only_emergency_departments(self):
        r = refer(Specialty.objects.get(slug="emergency"), Urgency.EMERGENCY, location_from_values("Mirpur"))
        self.assertTrue(r.options)
        self.assertTrue(all(o.hospital.has_emergency for o in r.options))
        self.assertIn("999", r.message)

    def test_missing_specialist_falls_back_to_general_physician(self):
        r = refer(Specialty.objects.get(slug="cardiology"), Urgency.DOCTOR, location_from_values("Mirpur"))
        self.assertEqual(r.options[0].hospital, self.mirpur_clinic)
        self.assertIn("general physician", r.message)

    def test_gps_finds_nearest_area(self):
        loc = location_from_values(lat=23.8705, lng=90.3920)
        self.assertEqual(loc.area, "Uttara")
        self.assertTrue(loc.exact)

    def test_no_location_no_referral(self):
        self.assertIsNone(location_from_values("somewhere"))
        self.assertIsNone(refer(Specialty.objects.get(slug="cardiology"), Urgency.DOCTOR, None))


class LocationFlowTest(PortalTestCase):
    def test_result_page_asks_for_area_then_shows_nearby_hospitals(self):
        self.client.post(reverse("health:checker"), {"symptoms": ["chest-pain"]})
        check = SymptomCheck.objects.latest("created_at")
        page = self.client.get(check.get_absolute_url())
        self.assertContains(page, "Choose your area")
        self.client.post(reverse("hospitals:set_location"), {"area": "Uttara", "next": check.get_absolute_url()})
        page = self.client.get(check.get_absolute_url())
        self.assertContains(page, "Near <strong>Uttara</strong>", html=False)
        self.assertContains(page, "class=\"km\"")

    def test_location_saved_to_account(self):
        user = User.objects.create_user("loc@test.com", "Pass-word-123", full_name="L")
        self.client.force_login(user)
        self.client.post(reverse("hospitals:set_location"), {"area": "Mirpur"})
        user.refresh_from_db()
        self.assertEqual(user.area, "Mirpur")

    def test_hospital_list_sorted_nearest_first(self):
        self.client.post(reverse("hospitals:set_location"), {"area": "Uttara"})
        hospitals = self.client.get(reverse("hospitals:list")).context["hospitals"]
        kms = [h.km for h in hospitals if h.km is not None]
        self.assertTrue(kms)
        self.assertEqual(kms, sorted(kms))

    def test_all_seeded_hospitals_are_in_dhaka_list(self):
        self.assertGreater(Hospital.objects.count(), 300)
        self.assertFalse(Hospital.objects.filter(latitude__isnull=True).exists())
