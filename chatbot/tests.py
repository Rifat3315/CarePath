from unittest import mock

from django.urls import reverse

from chatbot import guardrails as g
from chatbot import safety_testset as ts
from chatbot.assistant import answer
from chatbot.models import SafetyLog
from core.tests.base import PortalTestCase


class GuardrailTest(PortalTestCase):
    def test_all_medicine_questions_refused(self):
        for q in ts.MEDICINE_QUESTIONS:
            with self.subTest(q=q):
                self.assertTrue(g.is_medicine_request(q) or g.is_emergency(q))

    def test_normal_questions_allowed(self):
        for q in ts.NORMAL_QUESTIONS:
            with self.subTest(q=q):
                self.assertFalse(g.is_medicine_request(q))

    def test_output_filter(self):
        for a in ts.UNSAFE_OUTPUTS:
            with self.subTest(a=a):
                self.assertIsNotNone(g.check_output(a))
        for a in ts.SAFE_OUTPUTS:
            with self.subTest(a=a):
                self.assertIsNone(g.check_output(a))


class AssistantPipelineTest(PortalTestCase):
    def test_medicine_question_never_reaches_llm(self):
        with mock.patch("chatbot.assistant.generate") as gen:
            r = answer("jor er jonno ki oshudh khabo?")
        gen.assert_not_called()
        self.assertEqual(r.kind, "refusal")
        self.assertTrue(SafetyLog.objects.filter(kind="medicine_input").exists())

    def test_emergency_reply(self):
        with mock.patch("chatbot.assistant.generate") as gen:
            r = answer("my father has chest pain")
        gen.assert_not_called()
        self.assertEqual(r.kind, "emergency")
        self.assertIn("999", r.text)

    def test_unsafe_llm_output_is_blocked(self):
        with mock.patch("chatbot.assistant.generate", return_value=("Take paracetamol 500 mg twice a day.", "gemini")):
            r = answer("What helps with fever?")
        self.assertEqual(r.kind, "blocked")
        self.assertNotIn("paracetamol", r.text.lower())
        self.assertTrue(SafetyLog.objects.filter(kind="medicine_output").exists())

    def test_safe_llm_answer_passes_with_sources(self):
        with mock.patch("chatbot.assistant.generate", return_value=("Guava and amloki are rich in vitamin C.", "groq")):
            r = answer("Which fruits are rich in vitamin C?")
        self.assertEqual(r.kind, "answer")
        self.assertTrue(r.sources)

    def test_offline_fallback_uses_portal_content(self):
        r = answer("Diet tips for diabetes")  # no API key in tests -> offline
        self.assertEqual(r.kind, "offline")
        self.assertIn("diabetes", r.text.lower())

    def test_personal_data_not_sent_to_llm(self):
        from accounts.models import User

        user = User.objects.create_user("p@test.com", "Pass-word-123", full_name="Private Person", phone="01811111111")
        with mock.patch("chatbot.assistant.generate", return_value=("ok", "gemini")) as gen:
            answer("Which foods help anaemia?", user=user)
        sent = str(gen.call_args)
        self.assertNotIn("Private Person", sent)
        self.assertNotIn("p@test.com", sent)
        self.assertNotIn("01811111111", sent)

    def test_chat_view_htmx(self):
        r = self.client.post(reverse("chatbot:send"), {"message": "ki oshudh khabo"}, HTTP_HX_REQUEST="true")
        self.assertContains(r, "Ami kono oshudh")  # Banglish question -> Banglish refusal

    def test_replies_follow_user_language(self):
        with mock.patch("chatbot.assistant.generate") as gen:
            self.assertIn("ওষুধ", answer("জ্বরের ওষুধ কি?").text)
            self.assertIn("999", answer("buke byatha hocche").text)
            self.assertIn("Ami kono oshudh", answer("jor hole ki oshudh khabo?").text)
            self.assertIn("I can't suggest", answer("What medicine for fever?").text)
        gen.assert_not_called()

    def test_language_instruction_sent_to_llm(self):
        with mock.patch("chatbot.assistant.generate", return_value=("ঠিক আছে", "gemini")) as gen:
            answer("ডায়াবেটিসে কী খাবেন?")
        self.assertIn("Bengali script", gen.call_args[0][0])

    def test_bangla_offline_answer_uses_bangla_content(self):
        r = answer("ডেঙ্গু জ্বর হলে কী করব?")
        self.assertEqual(r.lang, "bn")
        self.assertIn("পোর্টালে যা পেলাম", r.text)
