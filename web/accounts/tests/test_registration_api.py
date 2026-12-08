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


class LoginApiTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="app_login_test",
            email="login@example.com",
            password="CorrectPassword!2026",
            first_name="Иван",
            last_name="Петров",
        )
        AppUserProfile.objects.create(
            user=self.user,
            email="login@example.com",
            phone="+79990000000",
        )

    def test_login_returns_token_and_user_data(self):
        response = self.client.post(
            "/api/accounts/login/",
            {
                "email": "LOGIN@EXAMPLE.COM",
                "password": "CorrectPassword!2026",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["token"])
        self.assertEqual(response.data["user"]["id"], self.user.pk)
        self.assertEqual(response.data["user"]["email"], "login@example.com")
        self.assertEqual(response.data["user"]["phone"], "+79990000000")
        self.assertFalse(response.data["user"]["is_staff"])
        self.assertFalse(response.data["user"]["is_superuser"])

    def test_login_rejects_wrong_password(self):
        response = self.client.post(
            "/api/accounts/login/",
            {
                "email": "login@example.com",
                "password": "WrongPassword!2026",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("Неверный email или пароль.", str(response.data))

    def test_login_rejects_unknown_email(self):
        response = self.client.post(
            "/api/accounts/login/",
            {
                "email": "unknown@example.com",
                "password": "CorrectPassword!2026",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("Неверный email или пароль.", str(response.data))

    def test_login_rejects_inactive_user(self):
        self.user.is_active = False
        self.user.save(update_fields=["is_active"])

        response = self.client.post(
            "/api/accounts/login/",
            {
                "email": "login@example.com",
                "password": "CorrectPassword!2026",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("Неверный email или пароль.", str(response.data))
