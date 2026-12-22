from io import BytesIO
import tempfile
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import override_settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from django.utils.datastructures import MultiValueDict
from knox.models import AuthToken
from PIL import Image
from rest_framework.test import APITestCase

from accounts.models import AppUserProfile, TelegramUser
from catalog.models import City, Listing, ListingPhoto, MaterialType
from catalog.serializers import (
    ALLOWED_LISTING_PHOTO_FORMATS,
    MAX_LISTING_PHOTOS,
    ListingPhotoUploadSerializer,
)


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

    def test_listing_creation_logs_unexpected_exception_with_stage(self):
        self.authenticate_as(self.user)

        with patch(
            "catalog.api_views.ListingCreateSerializer.save",
            side_effect=RuntimeError("diagnostic test failure"),
        ):
            with self.assertLogs("django.request", level="ERROR") as captured:
                with self.assertRaises(RuntimeError):
                    self.client.post(
                        "/api/catalog/listings/",
                        {"title": "Объявление для проверки логирования"},
                        format="json",
                    )

        self.assertTrue(
            any(
                "stage=save_listing_and_photos" in message
                and "user_id=" in message
                and "Traceback" in message
                for message in captured.output
            ),
            captured.output,
        )
        self.assertEqual(Listing.objects.count(), 0)

    def test_listing_api_accepts_and_returns_coordinates(self):
        self.authenticate_as(self.user)

        response = self.client.post(
            "/api/catalog/listings/",
            {
                "title": "Песок с координатами",
                "material_type_id": self.material.pk,
                "city_id": self.city.pk,
                "latitude": "59.934280",
                "longitude": "30.335099",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["latitude"], 59.93428)
        self.assertEqual(response.data["longitude"], 30.335099)

        detail_response = self.client.get(
            f"/api/catalog/listings/{response.data['id']}/"
        )
        self.assertEqual(detail_response.status_code, 200)
        self.assertEqual(detail_response.data["latitude"], 59.93428)
        self.assertEqual(detail_response.data["longitude"], 30.335099)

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


class ListingPhotoSerializerTests(APITestCase):
    @staticmethod
    def make_image(image_format="JPEG", filename=None, extra_bytes=b""):
        buffer = BytesIO()
        Image.new("RGB", (2, 2), color="orange").save(buffer, format=image_format)
        content = buffer.getvalue() + extra_bytes
        extensions = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp", "GIF": "gif"}
        content_types = {
            "JPEG": "image/jpeg",
            "PNG": "image/png",
            "WEBP": "image/webp",
            "GIF": "image/gif",
        }
        filename = filename or f"photo.{extensions[image_format].lower()}"
        return SimpleUploadedFile(
            filename,
            content,
            content_type=content_types[image_format],
        )

    def test_accepts_valid_jpeg_photo(self):
        serializer = ListingPhotoUploadSerializer(
            data=MultiValueDict({"photos": [self.make_image()]})
        )

        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(len(serializer.validated_data["photos"]), 1)

    def test_accepts_supported_image_formats(self):
        for image_format in ALLOWED_LISTING_PHOTO_FORMATS:
            with self.subTest(image_format=image_format):
                serializer = ListingPhotoUploadSerializer(
                    data=MultiValueDict(
                        {"photos": [self.make_image(image_format)]}
                    )
                )
                self.assertTrue(serializer.is_valid(), serializer.errors)

    def test_rejects_more_than_five_photos(self):
        photos = [self.make_image(filename=f"photo-{index}.jpg") for index in range(
            MAX_LISTING_PHOTOS + 1
        )]
        serializer = ListingPhotoUploadSerializer(
            data=MultiValueDict({"photos": photos})
        )

        self.assertFalse(serializer.is_valid())
        self.assertIn("photos", serializer.errors)

    def test_rejects_unsupported_image_format(self):
        serializer = ListingPhotoUploadSerializer(
            data=MultiValueDict({"photos": [self.make_image("GIF")]})
        )

        self.assertFalse(serializer.is_valid())
        self.assertIn("photos", serializer.errors)

    def test_rejects_file_larger_than_ten_megabytes(self):
        oversized_image = self.make_image(extra_bytes=b"x" * (10 * 1024 * 1024))
        serializer = ListingPhotoUploadSerializer(
            data=MultiValueDict({"photos": [oversized_image]})
        )

        self.assertFalse(serializer.is_valid())
        self.assertIn("photos", serializer.errors)

    def test_rejects_invalid_image_content(self):
        invalid_image = SimpleUploadedFile(
            "not-an-image.jpg",
            b"this is not an image",
            content_type="image/jpeg",
        )
        serializer = ListingPhotoUploadSerializer(
            data=MultiValueDict({"photos": [invalid_image]})
        )

        self.assertFalse(serializer.is_valid())
        self.assertIn("photos", serializer.errors)


class ListingPhotoUploadApiTests(APITestCase):
    def setUp(self):
        from catalog.models import ListingPhoto

        self.ListingPhoto = ListingPhoto
        self.media_dir = tempfile.TemporaryDirectory()
        self.media_override = override_settings(MEDIA_ROOT=self.media_dir.name)
        self.media_override.enable()

        self.user = User.objects.create_user(
            username="photo_owner",
            email="photo-owner@example.com",
            password="StrongPassword!2026",
        )
        AppUserProfile.objects.create(user=self.user, email=self.user.email)
        self.material = MaterialType.objects.create(
            name="Песок для фото",
            slug="pesok-dlya-foto",
        )
        self.city = City.objects.create(
            name="Город для фото",
            region="Ленинградская область",
        )
        _, token = AuthToken.objects.create(self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token}")

    def tearDown(self):
        self.media_override.disable()
        self.media_dir.cleanup()
        super().tearDown()

    @staticmethod
    def make_jpeg():
        buffer = BytesIO()
        Image.new("RGB", (4, 4), color="orange").save(buffer, format="JPEG")
        return SimpleUploadedFile(
            "listing-photo.jpg",
            buffer.getvalue(),
            content_type="image/jpeg",
        )

    def test_authenticated_user_can_create_listing_with_multiple_photos(self):
        payload = {
            "title": "Песок с фотографиями",
            "description": "Объявление с двумя изображениями",
            "material_type_id": str(self.material.pk),
            "city_id": str(self.city.pk),
            "photos": [self.make_jpeg(), self.make_jpeg()],
        }
        response = self.client.post(
            "/api/catalog/listings/", payload, format="multipart"
        )

        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(len(response.data["photos"]), 2)
        self.assertEqual(self.ListingPhoto.objects.count(), 2)
        self.assertEqual([p["position"] for p in response.data["photos"]], [0, 1])
        for photo in response.data["photos"]:
            self.assertTrue(photo["id"])
            self.assertTrue(photo["image"].startswith("http://testserver/media/"))

    def test_photo_upload_still_requires_authentication(self):
        self.client.credentials()
        payload = MultiValueDict({
            "title": ["Без авторизации"],
            "photos": [self.make_jpeg()],
        })
        response = self.client.post(
            "/api/catalog/listings/", payload, format="multipart"
        )

        self.assertEqual(response.status_code, 401)
        self.assertEqual(self.ListingPhoto.objects.count(), 0)


class ListingPhotoManagementApiTests(APITestCase):
    def setUp(self):
        self.media_dir = tempfile.TemporaryDirectory()
        self.media_override = override_settings(MEDIA_ROOT=self.media_dir.name)
        self.media_override.enable()
        self.user = User.objects.create_user(
            username="photo_manager",
            email="photo-manager@example.com",
            password="StrongPassword!2026",
        )
        self.other_user = User.objects.create_user(
            username="photo_manager_other",
            email="photo-manager-other@example.com",
            password="StrongPassword!2026",
        )
        _, token = AuthToken.objects.create(self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token}")
        self.listing = Listing.objects.create(
            app_user=self.user,
            title="Объявление для управления фото",
            status=Listing.Status.ACTIVE,
        )

    def tearDown(self):
        self.media_override.disable()
        self.media_dir.cleanup()
        super().tearDown()

    @staticmethod
    def make_jpeg(name="photo.jpg"):
        buffer = BytesIO()
        Image.new("RGB", (4, 4), color="orange").save(buffer, format="JPEG")
        return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/jpeg")

    def create_photo(self, listing=None, name="photo.jpg", position=0):
        return ListingPhoto.objects.create(
            listing=listing or self.listing,
            image=self.make_jpeg(name),
            position=position,
        )

    def test_owner_can_add_photos_to_existing_listing(self):
        response = self.client.post(
            f"/api/catalog/listings/{self.listing.pk}/photos/",
            {"photos": [self.make_jpeg("new-1.jpg"), self.make_jpeg("new-2.jpg")]},
            format="multipart",
        )

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(len(response.data["photos"]), 2)
        self.assertEqual([photo["position"] for photo in response.data["photos"]], [0, 1])

    def test_add_photos_respects_total_limit_of_five(self):
        for position in range(5):
            self.create_photo(name=f"existing-{position}.jpg", position=position)

        response = self.client.post(
            f"/api/catalog/listings/{self.listing.pk}/photos/",
            {"photos": [self.make_jpeg("sixth.jpg")]},
            format="multipart",
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.listing.photos.count(), 5)

    def test_user_cannot_add_photos_to_another_users_listing(self):
        other_listing = Listing.objects.create(
            app_user=self.other_user,
            title="Чужое объявление",
        )

        response = self.client.post(
            f"/api/catalog/listings/{other_listing.pk}/photos/",
            {"photos": [self.make_jpeg()]},
            format="multipart",
        )

        self.assertEqual(response.status_code, 404)
        self.assertEqual(other_listing.photos.count(), 0)

    def test_owner_can_delete_photo_and_physical_file(self):
        photo = self.create_photo()
        storage = photo.image.storage
        image_name = photo.image.name

        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.delete(
                f"/api/catalog/listings/{self.listing.pk}/photos/{photo.pk}/"
            )

        self.assertEqual(response.status_code, 204)
        self.assertFalse(ListingPhoto.objects.filter(pk=photo.pk).exists())
        self.assertFalse(storage.exists(image_name))

    def test_user_cannot_delete_photo_from_another_listing(self):
        other_listing = Listing.objects.create(
            app_user=self.other_user,
            title="Чужое объявление",
        )
        photo = self.create_photo(listing=other_listing)

        response = self.client.delete(
            f"/api/catalog/listings/{self.listing.pk}/photos/{photo.pk}/"
        )

        self.assertEqual(response.status_code, 404)
        self.assertTrue(ListingPhoto.objects.filter(pk=photo.pk).exists())

    def test_owner_can_reorder_all_photos(self):
        photos = [
            self.create_photo(name=f"ordered-{index}.jpg", position=index)
            for index in range(3)
        ]
        ordered_ids = [str(photo.pk) for photo in reversed(photos)]

        response = self.client.patch(
            f"/api/catalog/listings/{self.listing.pk}/photos/order/",
            {"photo_ids": ordered_ids},
            format="json",
        )

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(
            [photo["id"] for photo in response.data["photos"]], ordered_ids
        )
        self.assertEqual(
            [photo["position"] for photo in response.data["photos"]], [0, 1, 2]
        )

    def test_reorder_rejects_missing_or_duplicate_photo_ids(self):
        first = self.create_photo(name="first.jpg", position=0)
        self.create_photo(name="second.jpg", position=1)

        response = self.client.patch(
            f"/api/catalog/listings/{self.listing.pk}/photos/order/",
            {"photo_ids": [str(first.pk), str(first.pk)]},
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.listing.photos.count(), 2)

    def test_delete_compacts_positions_before_next_upload(self):
        first = self.create_photo(name="first-in-sequence.jpg", position=0)
        middle = self.create_photo(name="middle-in-sequence.jpg", position=1)
        last = self.create_photo(name="last-in-sequence.jpg", position=2)

        with self.captureOnCommitCallbacks(execute=True):
            delete_response = self.client.delete(
                f"/api/catalog/listings/{self.listing.pk}/photos/{middle.pk}/"
            )

        self.assertEqual(delete_response.status_code, 204)
        self.assertEqual(
            list(self.listing.photos.values_list("position", flat=True)),
            [0, 1],
        )

        add_response = self.client.post(
            f"/api/catalog/listings/{self.listing.pk}/photos/",
            {"photos": [self.make_jpeg("appended-after-delete.jpg")]},
            format="multipart",
        )

        self.assertEqual(add_response.status_code, 200, add_response.data)
        self.assertEqual(
            [photo["position"] for photo in add_response.data["photos"]],
            [0, 1, 2],
        )
        self.assertEqual(
            set(photo["id"] for photo in add_response.data["photos"]),
            {str(first.pk), str(last.pk), add_response.data["photos"][2]["id"]},
        )
    def test_add_photos_requires_at_least_one_file(self):
        response = self.client.post(
            f"/api/catalog/listings/{self.listing.pk}/photos/",
            {},
            format="multipart",
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.listing.photos.count(), 0)
