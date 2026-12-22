import re
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase

from accounts.models import AppUserProfile
from catalog.models import City, Listing, ListingPhoto, MaterialType


class CreateTestChatDataCommandTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        for pk, name, slug in (
            (1, "Тестовый песок", "test-sand"),
            (5, "Тестовый щебень", "test-gravel"),
            (14, "Тестовый грунт", "test-soil"),
        ):
            MaterialType.objects.create(
                pk=pk,
                name=name,
                slug=slug,
                is_active=True,
            )

        for pk, name in (
            (1, "Санкт-Петербург"),
            (2, "Гатчина"),
            (3, "Всеволожск"),
        ):
            City.objects.create(
                pk=pk,
                name=name,
                region="Тестовый регион",
                is_active=True,
            )

    def test_creates_two_android_users_and_three_owned_listings_idempotently(self):
        first_output = StringIO()
        call_command("create_test_chat_data", stdout=first_output)

        User = get_user_model()
        seller = User.objects.get(username="sandstream_test_seller")
        buyer = User.objects.get(username="sandstream_test_buyer")

        self.assertNotEqual(seller.pk, buyer.pk)
        self.assertFalse(seller.is_staff)
        self.assertFalse(seller.is_superuser)
        self.assertFalse(buyer.is_staff)
        self.assertFalse(buyer.is_superuser)
        self.assertTrue(seller.is_active)
        self.assertTrue(buyer.is_active)
        self.assertTrue(AppUserProfile.objects.filter(user=seller).exists())
        self.assertTrue(AppUserProfile.objects.filter(user=buyer).exists())

        seller_password = re.search(
            r"Продавец: seller@sandstream\.test / (\S+)",
            first_output.getvalue(),
        ).group(1)
        buyer_password = re.search(
            r"Покупатель: buyer@sandstream\.test / (\S+)",
            first_output.getvalue(),
        ).group(1)
        self.assertTrue(seller.check_password(seller_password))
        self.assertTrue(buyer.check_password(buyer_password))

        listings = Listing.objects.filter(title__startswith="[CHAT TEST]")
        self.assertEqual(listings.count(), 3)
        for listing in listings:
            self.assertEqual(listing.app_user_id, seller.pk)
            self.assertIsNone(listing.seller_id)
            self.assertEqual(listing.status, Listing.Status.ACTIVE)
            self.assertIsNotNone(listing.published_at)
            photo = ListingPhoto.objects.get(listing=listing)
            self.assertTrue(photo.image.name.startswith("listings/26/12/"))

        second_output = StringIO()
        call_command("create_test_chat_data", stdout=second_output)

        self.assertEqual(User.objects.filter(
            username__in=["sandstream_test_seller", "sandstream_test_buyer"]
        ).count(), 2)
        self.assertEqual(
            Listing.objects.filter(title__startswith="[CHAT TEST]").count(),
            3,
        )
        self.assertEqual(
            ListingPhoto.objects.filter(listing__title__startswith="[CHAT TEST]").count(),
            3,
        )
        self.assertNotIn("seller@sandstream.test /", second_output.getvalue())
        self.assertNotIn("buyer@sandstream.test /", second_output.getvalue())
        self.assertTrue(seller.check_password(seller_password))
        self.assertTrue(buyer.check_password(buyer_password))
