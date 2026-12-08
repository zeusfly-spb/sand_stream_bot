from django.contrib.auth import get_user_model
from django.utils import timezone
from knox.models import AuthToken
from rest_framework.test import APITestCase

from accounts.models import AppUserProfile, TelegramUser
from catalog.models import City, Listing, MaterialType


User = get_user_model()


class ListingApiTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="listing_owner",
            email="listing-owner@example.com",
            password="StrongPassword!2026",
        )
        AppUserProfile.objects.create(
            user=self.user,
            email="listing-owner@example.com",
            phone="+79991112233",
        )
        self.other_user = User.objects.create_user(
            username="other_listing_owner",
            email="other-owner@example.com",
            password="StrongPassword!2026",
        )
        self.material = MaterialType.objects.create(
            name="Песок тестовый",
            slug="pesok-testovy",
        )
        self.city = City.objects.create(
            name="Тестовый город",
            region="Ленинградская область",
        )

    def authenticate_as(self, user):
        _, token = AuthToken.objects.create(user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token}")

    def create_app_listing(self, owner=None, title="Тестовое объявление"):
        return Listing.objects.create(
            app_user=owner or self.user,
            title=title,
            material_type=self.material,
            city=self.city,
            status=Listing.Status.ACTIVE,
            published_at=timezone.now(),
        )

    def test_listing_creation_requires_authentication(self):
        response = self.client.post(
            "/api/catalog/listings/",
            {"title": "Без авторизации"},
            format="json",
        )
        self.assertEqual(response.status_code, 401)
        self.assertEqual(Listing.objects.count(), 0)
        self.assertEqual(TelegramUser.objects.count(), 0)

    def test_authenticated_user_can_create_listing(self):
        self.authenticate_as(self.user)

        response = self.client.post(
            "/api/catalog/listings/",
            {
                "title": "Песок с доставкой",
                "description": "Карьерный песок",
                "material_type_id": self.material.pk,
                "city_id": self.city.pk,
                "price": "1200.00",
                "price_unit": "за м³",
                "quantity": "от 20",
                "quantity_unit": "м³",
                "seller_telegram_id": 123456789,
                "app_user": self.other_user.pk,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        listing = Listing.objects.get(pk=response.data["id"])
        self.assertEqual(listing.app_user, self.user)
        self.assertIsNone(listing.seller)
        self.assertEqual(listing.contact_phone, "+79991112233")
        self.assertEqual(TelegramUser.objects.count(), 0)

    def test_my_listings_returns_only_current_users_listings(self):
        own_listing = self.create_app_listing()
        self.create_app_listing(self.other_user, "Чужое объявление")
        self.authenticate_as(self.user)

        response = self.client.get("/api/catalog/my-listings/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["id"], str(own_listing.pk))

    def test_my_listings_requires_authentication(self):
        response = self.client.get("/api/catalog/my-listings/")
        self.assertEqual(response.status_code, 401)

    def test_owner_can_update_own_listing(self):
        listing = self.create_app_listing()
        self.authenticate_as(self.user)

        response = self.client.patch(
            f"/api/catalog/listings/{listing.pk}/",
            {"title": "Обновлённый заголовок", "price": "1500.00"},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        listing.refresh_from_db()
        self.assertEqual(listing.title, "Обновлённый заголовок")
        self.assertEqual(str(listing.price), "1500.00")

    def test_user_cannot_update_another_users_listing(self):
        listing = self.create_app_listing(self.other_user)
        self.authenticate_as(self.user)

        response = self.client.patch(
            f"/api/catalog/listings/{listing.pk}/",
            {"title": "Попытка изменить чужое"},
            format="json",
        )

        self.assertEqual(response.status_code, 404)
        listing.refresh_from_db()
        self.assertEqual(listing.title, "Тестовое объявление")

    def test_owner_can_delete_own_listing(self):
        listing = self.create_app_listing()
        self.authenticate_as(self.user)

        response = self.client.delete(f"/api/catalog/listings/{listing.pk}/")

        self.assertEqual(response.status_code, 204)
        self.assertFalse(Listing.objects.filter(pk=listing.pk).exists())

    def test_user_cannot_delete_another_users_listing(self):
        listing = self.create_app_listing(self.other_user)
        self.authenticate_as(self.user)

        response = self.client.delete(f"/api/catalog/listings/{listing.pk}/")

        self.assertEqual(response.status_code, 404)
        self.assertTrue(Listing.objects.filter(pk=listing.pk).exists())

    def test_update_and_delete_require_authentication(self):
        listing = self.create_app_listing()

        patch_response = self.client.patch(
            f"/api/catalog/listings/{listing.pk}/",
            {"title": "Неавторизованное изменение"},
            format="json",
        )
        delete_response = self.client.delete(
            f"/api/catalog/listings/{listing.pk}/"
        )

        self.assertEqual(patch_response.status_code, 401)
        self.assertEqual(delete_response.status_code, 401)

    def test_public_catalog_still_shows_active_telegram_listings(self):
        telegram_seller = TelegramUser.objects.create(
            telegram_id=987654321,
            first_name="Telegram поставщик",
        )
        telegram_listing = Listing.objects.create(
            seller=telegram_seller,
            title="Объявление из Telegram",
            status=Listing.Status.ACTIVE,
        )

        response = self.client.get("/api/catalog/listings/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["id"], str(telegram_listing.pk))
