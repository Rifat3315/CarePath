from django.urls import reverse

from core.tests.base import PortalTestCase
from health.models import SymptomCheck, Urgency
from health.triage import match_free_text, run_triage


class TriageTest(PortalTestCase):
    def test_red_flag_always_emergency(self):
        for symptoms in (["chest-pain"], ["headache", "face-drooping"], ["cough", "severe-breathing-difficulty"], ["fever", "bleeding-gums-nose"]):
            with self.subTest(symptoms=symptoms):
                r = run_triage(symptoms)
                self.assertEqual(r.urgency, Urgency.EMERGENCY)
                self.assertEqual(r.specialty.slug, "emergency")
                self.assertTrue(r.red_flags)

    def test_dengue_pattern_refers_to_doctor(self):
        r = run_triage(["high-fever", "severe-headache", "pain-behind-eyes", "joint-pain"])
        self.assertEqual(r.top_condition.slug, "dengue")
        self.assertEqual(r.urgency, Urgency.DOCTOR)

    def test_specialist_referral(self):
        r = run_triage(["heartburn", "acid-reflux", "bloating"])
        self.assertEqual(r.top_condition.slug, "gerd")
        self.assertEqual(r.specialty.slug, "gastroenterology")

    def test_low_confidence_goes_to_general_physician(self):
        r = run_triage(["fatigue"])
        self.assertTrue(r.low_confidence)
        self.assertEqual(r.specialty.slug, "general-medicine")

    def test_free_text_bangla_and_banglish(self):
        self.assertIn("fever", match_free_text("amar jor ar kashi"))
        self.assertIn("cough", match_free_text("amar jor ar kashi"))
        self.assertIn("headache", match_free_text("মাথা ব্যথা করছে"))
        self.assertIn("severe-breathing-difficulty", match_free_text("I can't breathe"))

    def test_checker_flow_and_privacy(self):
        r = self.client.post(reverse("health:checker"), {"symptoms": ["runny-nose", "sneezing", "sore-throat"]})
        check = SymptomCheck.objects.latest("created_at")
        self.assertRedirects(r, check.get_absolute_url())
        page = self.client.get(check.get_absolute_url())
        self.assertContains(page, "not a diagnosis")
        # another visitor cannot open the result
        other = self.client_class()
        self.assertEqual(other.get(check.get_absolute_url()).status_code, 302)

    def test_result_never_mentions_medicine_category(self):
        self.client.post(reverse("health:checker"), {"symptoms": ["excessive-thirst", "frequent-urination", "fatigue"]})
        check = SymptomCheck.objects.latest("created_at")
        page = self.client.get(check.get_absolute_url())
        self.assertNotContains(page, "tablet")
        self.assertContains(page, "Endocrinologist")
