from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from accounts.models import AppUserProfile, TelegramUser


User = get_user_model()


class RegistrationApiTests(APITestCase):
    def test_registration_creates_regular_user_and_returns_token(self):
        response = self.client.post(
            "/api/accounts/register/",
            {
                "email": "New.User@Example.com",
                "password": "SandStream!2026Strong",
                "first_name": "Иван",
                "last_name": "Петров",
                "is_staff": True,
                "is_superuser": True,
                "role": "admin",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertIn("token", response.data)
        self.assertTrue(response.data["token"])
        self.assertEqual(response.data["user"]["email"], "new.user@example.com")
        self.assertFalse(response.data["user"]["is_staff"])
        self.assertFalse(response.data["user"]["is_superuser"])

        user = User.objects.get(email="new.user@example.com")
        self.assertTrue(user.is_active)
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertTrue(user.check_password("SandStream!2026Strong"))

        profile = AppUserProfile.objects.get(user=user)
        self.assertEqual(profile.email, "new.user@example.com")
        self.assertEqual(profile.phone, "")
        self.assertEqual(TelegramUser.objects.count(), 0)

    def test_registration_rejects_duplicate_email_case_insensitively(self):
        response = self.client.post(
            "/api/accounts/register/",
            {
                "email": "duplicate@example.com",
                "password": "SandStream!2026Strong",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201)

        duplicate_response = self.client.post(
            "/api/accounts/register/",
            {
                "email": "DUPLICATE@EXAMPLE.COM",
                "password": "Another!StrongPassword2026",
            },
            format="json",
        )

        self.assertEqual(duplicate_response.status_code, 400)
        self.assertEqual(User.objects.filter(email__iexact="duplicate@example.com").count(), 1)

    def test_registration_rejects_weak_password(self):
        response = self.client.post(
            "/api/accounts/register/",
            {
                "email": "weak@example.com",
                "password": "12345678",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertFalse(User.objects.filter(email__iexact="weak@example.com").exists())
