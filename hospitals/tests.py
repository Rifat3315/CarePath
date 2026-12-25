from django.urls import reverse

from accounts.models import User
from core.tests.base import PortalTestCase
from health.models import Specialty, SymptomCheck, Urgency
from hospitals.locations import DISTRICTS, haversine_km, match_dhaka_area, nearest_district, normalise_district
from hospitals.models import Hospital
from hospitals.referral import location_from_values, refer


def make(slug, name, ftype, specs, district, lat=None, lng=None, area="", emergency=False):
    from hospitals.locations import division_of
    h = Hospital.objects.create(slug=slug, name=name, facility_type=ftype, district=district, division=division_of(district),
                                area=area, address=area or district, latitude=lat, longitude=lng, has_emergency=emergency)
    h.specialties.set(Specialty.objects.filter(slug__in=specs))
    return h


class DhakaReferralTest(PortalTestCase):
    """Inside Dhaka: distances from the chosen area."""

    def setUp(self):
        Hospital.objects.all().delete()
        self.uttara_general = make("t-uttara-general", "Uttara General (test)", "private", ["general-medicine", "oncology", "emergency"],
                                   "Dhaka", 23.872, 90.398, "Uttara", True)
        self.cancer_centre = make("t-uttara-cancer", "Uttara Cancer Centre (test)", "specialised", ["oncology"], "Dhaka", 23.880, 90.390, "Uttara")
        self.old_dhaka = make("t-old-dhaka", "Old Dhaka Oncology (test)", "private", ["oncology", "general-medicine", "emergency"],
                              "Dhaka", 23.716, 90.400, "Lalbagh", True)
        self.mirpur_clinic = make("t-mirpur", "Mirpur Clinic (test)", "clinic", ["general-medicine"], "Dhaka", 23.807, 90.369, "Mirpur")

    def test_area_text_is_matched(self):
        self.assertEqual(match_dhaka_area("Uttara sector 10"), "Uttara")
        self.assertEqual(match_dhaka_area("house 5, Shah Ali, Mirpur 10"), "Shah Ali")
        self.assertIsNone(match_dhaka_area("Atlantis"))

    def test_haversine_known_distance(self):
        self.assertAlmostEqual(haversine_km(23.8740, 90.3960, 23.7330, 90.4172), 15.8, delta=1)

    def test_cancer_patient_in_uttara_gets_nearest_first_with_distance(self):
        r = refer(Specialty.objects.get(slug="oncology"), Urgency.DOCTOR, location_from_values("Dhaka", "Uttara sector 10"))
        names = [o.hospital.name for o in r.options]
        self.assertEqual(names[-1], "Old Dhaka Oncology (test)")
        self.assertEqual(set(names[:2]), {"Uttara General (test)", "Uttara Cancer Centre (test)"})
        self.assertEqual([o.km for o in r.options], sorted(o.km for o in r.options))
        self.assertEqual(next(o for o in r.options if o.hospital == self.cancer_centre).note, "Specialised centre")
        self.assertIsNone(r.first_step)  # specialist is close: no extra step needed

    def test_emergency_shows_only_emergency_departments(self):
        r = refer(Specialty.objects.get(slug="emergency"), Urgency.EMERGENCY, location_from_values("Dhaka", "Mirpur"))
        self.assertTrue(r.options and all(o.hospital.has_emergency for o in r.options))
        self.assertIn("999", r.message)

    def test_missing_specialist_falls_back_to_general_physician(self):
        r = refer(Specialty.objects.get(slug="cardiology"), Urgency.DOCTOR, location_from_values("Dhaka", "Mirpur"))
        self.assertEqual(r.options[0].hospital, self.mirpur_clinic)
        self.assertIn("general physician", r.message)

    def test_gps_finds_district_and_area(self):
        loc = location_from_values(lat=23.8705, lng=90.3920)
        self.assertEqual((loc.district, loc.area), ("Dhaka", "Uttara"))
        self.assertTrue(loc.exact)

    def test_old_saved_location_with_only_an_area_still_works(self):
        self.assertEqual(location_from_values(area="Mirpur").district, "Dhaka")

    def test_no_location_no_referral(self):
        self.assertIsNone(location_from_values("somewhere"))
        self.assertIsNone(refer(Specialty.objects.get(slug="cardiology"), Urgency.DOCTOR, None))


class BangladeshReferralTest(PortalTestCase):
    """Outside Dhaka: own district -> own division -> rest of the country, plus a local first step."""

    def setUp(self):
        Hospital.objects.all().delete()
        self.bogura_dh = make("t-bogura-dh", "Bogura District Hospital (test)", "district", ["general-medicine", "general-surgery", "emergency"], "Bogura", emergency=True)
        self.rajshahi_mc = make("t-rajshahi-mc", "Rajshahi Medical College (test)", "medical_college", ["general-medicine", "cardiology", "neurology", "emergency"], "Rajshahi", emergency=True)
        self.dhaka_onc = make("t-dhaka-onc", "Dhaka Cancer Institute (test)", "specialised", ["oncology"], "Dhaka", 23.78, 90.39, "Mohakhali")

    def test_district_names_and_gps(self):
        self.assertEqual(len(DISTRICTS), 64)
        self.assertEqual(normalise_district("Chittagong"), "Chattogram")
        self.assertEqual(normalise_district("Bogra District"), "Bogura")
        self.assertEqual(nearest_district(24.90, 91.87), "Sylhet")

    def test_general_care_stays_in_own_district(self):
        r = refer(Specialty.objects.get(slug="general-medicine"), Urgency.DOCTOR, location_from_values("Bogura"))
        self.assertEqual(r.options[0].hospital, self.bogura_dh)
        self.assertEqual(r.scope, "district")

    def test_specialist_comes_from_division_with_local_first_step(self):
        r = refer(Specialty.objects.get(slug="cardiology"), Urgency.DOCTOR, location_from_values("Bogura"))
        self.assertEqual(r.options[0].hospital, self.rajshahi_mc)
        self.assertEqual(r.scope, "division")
        self.assertEqual(r.first_step.hospital, self.bogura_dh)
        self.assertIn("Rajshahi", r.message)

    def test_specialist_not_in_division_comes_from_country(self):
        r = refer(Specialty.objects.get(slug="oncology"), Urgency.DOCTOR, location_from_values("Bogura"))
        self.assertEqual(r.options[0].hospital, self.dhaka_onc)
        self.assertEqual(r.scope, "country")
        self.assertEqual(r.first_step.hospital, self.bogura_dh)

    def test_emergency_nearest_anywhere(self):
        r = refer(Specialty.objects.get(slug="emergency"), Urgency.EMERGENCY, location_from_values("Bogura"))
        self.assertEqual(r.options[0].hospital, self.bogura_dh)


class LocationFlowTest(PortalTestCase):
    def test_result_page_asks_for_district_then_shows_nearby_hospitals(self):
        self.client.post(reverse("health:checker"), {"symptoms": ["chest-pain"]})
        check = SymptomCheck.objects.latest("created_at")
        page = self.client.get(check.get_absolute_url())
        self.assertContains(page, "Choose your district")
        self.client.post(reverse("hospitals:set_location"), {"district": "Dhaka", "area": "Uttara", "next": check.get_absolute_url()})
        page = self.client.get(check.get_absolute_url())
        self.assertContains(page, "Near <strong>Uttara, Dhaka</strong>", html=False)
        self.assertContains(page, "class=\"km\"")

    def test_location_saved_to_account(self):
        user = User.objects.create_user("loc@test.com", "Pass-word-123", full_name="L")
        self.client.force_login(user)
        self.client.post(reverse("hospitals:set_location"), {"district": "Sylhet", "area": "Mirpur"})
        user.refresh_from_db()
        self.assertEqual((user.district, user.area), ("Sylhet", ""))  # a Dhaka area is dropped outside Dhaka

    def test_hospital_list_sorted_nearest_first(self):
        self.client.post(reverse("hospitals:set_location"), {"district": "Dhaka", "area": "Uttara"})
        hospitals = self.client.get(reverse("hospitals:list")).context["hospitals"]
        kms = [h.km for h in hospitals if h.km is not None]
        self.assertTrue(kms)
        self.assertEqual(kms, sorted(kms))

    def test_filter_by_district(self):
        page = self.client.get(reverse("hospitals:list"), {"district_filter": "Sylhet"})
        self.assertTrue(page.context["hospitals"])
        self.assertTrue(all(h.district == "Sylhet" for h in page.context["hospitals"]))

    def test_seeded_hospitals_cover_all_64_districts(self):
        self.assertEqual(Hospital.objects.values("district").distinct().count(), 64)
        self.assertGreater(Hospital.objects.filter(district="Dhaka").count(), 300)
