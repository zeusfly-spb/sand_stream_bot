from django.contrib.auth import get_user_model
from django.utils import timezone
from knox.models import AuthToken
from rest_framework.test import APITestCase

from accounts.models import TelegramUser
from catalog.models import Listing
from messaging.models import Conversation, Message, PushDevice


User = get_user_model()


class MessagingApiTests(APITestCase):
    def setUp(self):
        self.buyer = User.objects.create_user(
            username="chat_buyer",
            email="chat-buyer@example.com",
            password="StrongPassword!2026",
        )
        self.seller = User.objects.create_user(
            username="chat_seller",
            email="chat-seller@example.com",
            password="StrongPassword!2026",
        )
        self.other_user = User.objects.create_user(
            username="chat_other",
            email="chat-other@example.com",
            password="StrongPassword!2026",
        )
        self.listing = Listing.objects.create(
            app_user=self.seller,
            title="Объявление для чата",
            status=Listing.Status.ACTIVE,
            published_at=timezone.now(),
        )
        self.authenticate_as(self.buyer)

    def authenticate_as(self, user):
        _, token = AuthToken.objects.create(user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token}")

    def open_conversation(self):
        return self.client.post(
            f"/api/messaging/listings/{self.listing.pk}/conversation/",
            {},
            format="json",
        )

    def test_buyer_can_start_conversation_for_app_listing(self):
        response = self.open_conversation()

        self.assertEqual(response.status_code, 201, response.data)
        conversation = Conversation.objects.get(pk=response.data["id"])
        self.assertEqual(conversation.buyer, self.buyer)
        self.assertEqual(conversation.seller, self.seller)
        self.assertEqual(conversation.listing, self.listing)

    def test_reopening_listing_returns_existing_conversation(self):
        first = self.open_conversation()
        second = self.open_conversation()

        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(first.data["id"], second.data["id"])
        self.assertEqual(Conversation.objects.count(), 1)

    def test_seller_cannot_start_conversation_with_self(self):
        self.authenticate_as(self.seller)

        response = self.open_conversation()

        self.assertEqual(response.status_code, 400)
        self.assertEqual(Conversation.objects.count(), 0)

    def test_telegram_listing_cannot_start_conversation(self):
        telegram_seller = TelegramUser.objects.create(
            telegram_id=123456789,
            first_name="Telegram seller",
        )
        telegram_listing = Listing.objects.create(
            seller=telegram_seller,
            title="Telegram listing",
            status=Listing.Status.ACTIVE,
        )

        response = self.client.post(
            f"/api/messaging/listings/{telegram_listing.pk}/conversation/",
            {},
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(Conversation.objects.count(), 0)

    def test_participant_can_send_message_and_other_user_sees_unread_count(self):
        opened = self.open_conversation()
        conversation_id = opened.data["id"]

        sent = self.client.post(
            f"/api/messaging/conversations/{conversation_id}/messages/",
            {"text": "Здравствуйте! Объявление актуально?"},
            format="json",
        )
        self.assertEqual(sent.status_code, 201, sent.data)
        self.assertEqual(sent.data["author_id"], self.buyer.pk)

        self.authenticate_as(self.seller)
        listing_response = self.client.get("/api/messaging/conversations/")

        self.assertEqual(listing_response.status_code, 200)
        self.assertEqual(len(listing_response.data), 1)
        self.assertEqual(listing_response.data[0]["unread_count"], 1)
        self.assertEqual(
            listing_response.data[0]["last_message"]["text"],
            "Здравствуйте! Объявление актуально?",
        )

    def test_non_participant_cannot_read_or_send_messages(self):
        conversation = Conversation.objects.create(
            listing=self.listing,
            buyer=self.buyer,
            seller=self.seller,
        )
        self.authenticate_as(self.other_user)

        read_response = self.client.get(
            f"/api/messaging/conversations/{conversation.pk}/messages/"
        )
        send_response = self.client.post(
            f"/api/messaging/conversations/{conversation.pk}/messages/",
            {"text": "Чужое сообщение"},
            format="json",
        )

        self.assertEqual(read_response.status_code, 404)
        self.assertEqual(send_response.status_code, 404)
        self.assertEqual(Message.objects.count(), 0)

    def test_read_endpoint_marks_only_incoming_messages(self):
        conversation = Conversation.objects.create(
            listing=self.listing,
            buyer=self.buyer,
            seller=self.seller,
        )
        incoming = Message.objects.create(
            conversation=conversation,
            author=self.seller,
            text="Ответ продавца",
        )
        own = Message.objects.create(
            conversation=conversation,
            author=self.buyer,
            text="Сообщение покупателя",
        )

        response = self.client.post(
            f"/api/messaging/conversations/{conversation.pk}/read/",
            {},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["marked_read"], 1)
        incoming.refresh_from_db()
        own.refresh_from_db()
        self.assertIsNotNone(incoming.read_at)
        self.assertIsNone(own.read_at)


class PushDeviceApiTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="push_user",
            email="push-user@example.com",
            password="StrongPassword!2026",
        )
        self.other = User.objects.create_user(
            username="push_other",
            email="push-other@example.com",
            password="StrongPassword!2026",
        )
        _, token = AuthToken.objects.create(self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token}")

    def test_user_can_register_and_deactivate_own_device(self):
        payload = {"token": "test-fcm-registration-token", "platform": "android"}
        registered = self.client.post(
            "/api/messaging/devices/", payload, format="json"
        )
        self.assertEqual(registered.status_code, 201, registered.data)
        self.assertTrue(
            PushDevice.objects.filter(user=self.user, token=payload["token"], is_active=True).exists()
        )

        deactivated = self.client.delete(
            "/api/messaging/devices/", payload, format="json"
        )
        self.assertEqual(deactivated.status_code, 200)
        self.assertFalse(
            PushDevice.objects.filter(user=self.user, token=payload["token"], is_active=True).exists()
        )

    def test_token_registration_moves_token_to_current_account(self):
        device = PushDevice.objects.create(
            user=self.other,
            token="shared-device-token",
            platform="android",
        )
        response = self.client.post(
            "/api/messaging/devices/",
            {"token": device.token, "platform": "android"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        device.refresh_from_db()
        self.assertEqual(device.user, self.user)
        self.assertTrue(device.is_active)
