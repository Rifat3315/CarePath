import re
from pathlib import Path

from django.conf import settings
from django.urls import reverse

from core.tests.base import PortalTestCase
from core.translations_bn import BN

TAG = re.compile(r"""\{%\s*t\s+(["'])(.*?)\1""")


class LanguageTest(PortalTestCase):
    def test_every_template_text_has_a_bangla_version(self):
        missing = set()
        for path in Path(settings.BASE_DIR).rglob("*.html"):
            if ".venv" in path.parts or "staticfiles" in path.parts:
                continue
            for m in TAG.finditer(path.read_text(encoding="utf-8")):
                if m.group(2) not in BN:
                    missing.add(f"{path.name}: {m.group(2)}")
        self.assertFalse(missing, "Add these to core/translations_bn.py:\n" + "\n".join(sorted(missing)))

    def switch(self, lang):
        return self.client.post(reverse("set_language"), {"language": lang, "next": "/"})

    def test_english_by_default(self):
        page = self.client.get(reverse("health:checker"))
        self.assertContains(page, "How are you feeling?")
        self.assertNotContains(page, "আপনি কেমন বোধ করছেন?")

    def test_bangla_switch_shows_only_bangla(self):
        self.switch("bn")
        page = self.client.get(reverse("health:checker"))
        self.assertContains(page, '<html lang="bn">', html=False)
        self.assertContains(page, "আপনি কেমন বোধ করছেন?")
        self.assertContains(page, "আমার লক্ষণ পরীক্ষা করুন")
        self.assertNotContains(page, "How are you feeling?")
        self.assertContains(page, "কাশি")  # symptom names in Bangla

    def test_bangla_shop_uses_bangla_product_text_and_digits(self):
        self.switch("bn")
        page = self.client.get(reverse("catalog:detail", args=["guava-peyara"]))
        self.assertContains(page, "পেয়ারা")
        self.assertContains(page, "ভিটামিন সি-এর অন্যতম সেরা দেশি উৎস।")
        self.assertContains(page, "৳১২০")

    def test_switch_back_to_english(self):
        self.switch("bn")
        self.switch("en")
        page = self.client.get(reverse("hospitals:list"))
        self.assertContains(page, "Find a hospital in Bangladesh")


class AdminLoginPageTest(PortalTestCase):
    def test_admin_login_page_uses_carepath_design_and_logs_in_staff(self):
        from accounts.models import User
        page = self.client.get("/admin/login/")
        self.assertContains(page, "admin-login-photo")
        User.objects.create_superuser("boss@example.com", "Boss@12345", full_name="Boss")
        res = self.client.post("/admin/login/?next=/admin/", {"username": "boss@example.com", "password": "Boss@12345", "next": "/admin/"})
        self.assertRedirects(res, "/admin/", fetch_redirect_response=False)

    def test_wrong_password_shows_error(self):
        page = self.client.post("/admin/login/", {"username": "x@example.com", "password": "nope"})
        self.assertContains(page, "not a staff account")
