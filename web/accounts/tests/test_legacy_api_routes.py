from django.test import SimpleTestCase


class LegacyApiRoutesTests(SimpleTestCase):
    def test_legacy_users_endpoint_is_not_available(self):
        response = self.client.get("/api/accounts/users/")
        self.assertEqual(response.status_code, 404)

    def test_legacy_subscriptions_endpoint_is_not_available(self):
        response = self.client.get("/api/catalog/subscriptions/")
        self.assertEqual(response.status_code, 404)
