from django.contrib.auth import get_user_model
from knox.models import AuthToken
from rest_framework.test import APITestCase

from accounts.models import AppUserProfile


User = get_user_model()


class AuthSessionApiTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="app_auth_test",
            email="auth@example.com",
            password="CorrectPassword!2026",
            first_name="Иван",
            last_name="Петров",
        )
        AppUserProfile.objects.create(
            user=self.user,
            email="auth@example.com",
            phone="+79990000000",
        )

    def create_token(self):
        _, token = AuthToken.objects.create(self.user)
        return token

    def authenticate(self, token):
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token}")

    def test_current_user_requires_authentication(self):
        response = self.client.get("/api/accounts/me/")
        self.assertEqual(response.status_code, 401)

    def test_current_user_returns_profile_for_valid_token(self):
        token = self.create_token()
        self.authenticate(token)

        response = self.client.get("/api/accounts/me/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["user"]["id"], self.user.pk)
        self.assertEqual(response.data["user"]["email"], "auth@example.com")
        self.assertEqual(response.data["user"]["phone"], "+79990000000")

    def test_logout_revokes_current_token(self):
        token = self.create_token()
        self.authenticate(token)

        logout_response = self.client.post("/api/accounts/logout/")
        self.assertEqual(logout_response.status_code, 204)

        current_user_response = self.client.get("/api/accounts/me/")
        self.assertEqual(current_user_response.status_code, 401)

    def test_logout_all_revokes_all_user_tokens(self):
        token_one = self.create_token()
        token_two = self.create_token()
        self.authenticate(token_one)

        logout_response = self.client.post("/api/accounts/logout-all/")
        self.assertEqual(logout_response.status_code, 204)

        self.authenticate(token_one)
        first_token_response = self.client.get("/api/accounts/me/")
        self.assertEqual(first_token_response.status_code, 401)

        self.authenticate(token_two)
        second_token_response = self.client.get("/api/accounts/me/")
        self.assertEqual(second_token_response.status_code, 401)

    def test_logout_requires_authentication(self):
        response = self.client.post("/api/accounts/logout/")
        self.assertEqual(response.status_code, 401)

    def test_logout_all_requires_authentication(self):
        response = self.client.post("/api/accounts/logout-all/")
        self.assertEqual(response.status_code, 401)
