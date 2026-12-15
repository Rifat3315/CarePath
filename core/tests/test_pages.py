from django.urls import reverse

from accounts.models import User
from catalog.models import Product
from hospitals.models import Hospital

from .base import PortalTestCase


class PublicPagesTest(PortalTestCase):
    def test_public_pages_render(self):
        product = Product.objects.first()
        hospital = Hospital.objects.first()
        urls = [
            reverse("core:home"), reverse("core:about"), reverse("core:safety"),
            reverse("health:checker"), reverse("catalog:list"), product.get_absolute_url(),
            reverse("hospitals:list"), hospital.get_absolute_url(), reverse("recommender:for_you"),
            reverse("chatbot:chat"), reverse("orders:cart"), reverse("accounts:login"), reverse("accounts:signup"),
            reverse("hospitals:list") + "?specialty=cardiology&lat=23.78&lng=90.40",
            reverse("catalog:list") + "?q=vitamin&sort=price_low&tag=vitamin-c",
        ]
        for url in urls:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_htmx_partials(self):
        r = self.client.get(reverse("catalog:list") + "?q=oats", HTTP_HX_REQUEST="true")
        self.assertContains(r, "Rolled oats")
        self.assertNotContains(r, "<html")

    def test_404_page(self):
        self.assertEqual(self.client.get("/no-such-page/").status_code, 404)

    def test_login_required_pages_redirect(self):
        for name in ["orders:checkout", "orders:list", "accounts:profile", "accounts:health_profile"]:
            with self.subTest(name=name):
                r = self.client.get(reverse(name))
                self.assertEqual(r.status_code, 302)
                self.assertIn(reverse("accounts:login"), r["Location"])

    def test_dashboard_staff_only(self):
        url = reverse("dashboard:index")
        self.assertEqual(self.client.get(url).status_code, 302)
        User.objects.create_user("u@test.com", "pass-12345-x", full_name="U")
        self.client.login(email="u@test.com", password="pass-12345-x")
        self.assertEqual(self.client.get(url).status_code, 302)
        admin = User.objects.create_superuser("boss@test.com", "Pass-word-123", full_name="Boss")
        self.client.force_login(admin)
        self.assertEqual(self.client.get(url).status_code, 200)


class AccountsTest(PortalTestCase):
    def test_signup_hashes_password_and_logs_in(self):
        r = self.client.post(reverse("accounts:signup"), {
            "full_name": "Kaniz Test", "email": "Kaniz@Example.com", "phone": "01712345678",
            "password1": "Str0ng-pass-123", "password2": "Str0ng-pass-123",
        })
        self.assertRedirects(r, reverse("accounts:health_profile"))
        user = User.objects.get(email="kaniz@example.com")
        self.assertNotEqual(user.password, "Str0ng-pass-123")
        self.assertTrue(user.password.startswith(("pbkdf2_", "argon2", "bcrypt")))

    def test_email_login(self):
        User.objects.create_user("a@b.com", "Pass-word-123", full_name="A B")
        r = self.client.post(reverse("accounts:login"), {"email": "a@b.com", "password": "Pass-word-123"})
        self.assertEqual(r.status_code, 302)
        self.client.logout()
        r = self.client.post(reverse("accounts:login"), {"email": "a@b.com", "password": "wrong"})
        self.assertContains(r, "incorrect")

    def test_health_profile_needs_consent(self):
        from health.models import Condition

        user = User.objects.create_user("h@b.com", "Pass-word-123", full_name="H")
        self.client.force_login(user)
        diabetes = Condition.objects.get(slug="diabetes")
        r = self.client.post(reverse("accounts:health_profile"), {"diet_preference": "any", "conditions": [diabetes.pk]})
        self.assertContains(r, "consent")
        r = self.client.post(reverse("accounts:health_profile"), {"diet_preference": "any", "conditions": [diabetes.pk], "consent": "on"})
        self.assertEqual(r.status_code, 302)
        user.refresh_from_db()
        self.assertTrue(user.health_profile.consent)
