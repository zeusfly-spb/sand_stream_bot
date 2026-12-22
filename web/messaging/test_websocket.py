from channels.db import database_sync_to_async
from channels.testing import WebsocketCommunicator
from django.contrib.auth import get_user_model
from django.test import TransactionTestCase, override_settings
from knox.models import AuthToken
from rest_framework.test import APIClient

from catalog.models import Listing
from config.asgi import application
from messaging.models import Conversation


User = get_user_model()


@override_settings(
    CHANNEL_LAYERS={
        "default": {"BACKEND": "channels.layers.InMemoryChannelLayer"}
    }
)
class ConversationWebSocketTests(TransactionTestCase):
    def setUp(self):
        self.buyer = User.objects.create_user(
            username="ws_buyer",
            email="ws-buyer@example.com",
            password="StrongPassword!2026",
        )
        self.seller = User.objects.create_user(
            username="ws_seller",
            email="ws-seller@example.com",
            password="StrongPassword!2026",
        )
        self.other = User.objects.create_user(
            username="ws_other",
            email="ws-other@example.com",
            password="StrongPassword!2026",
        )
        listing = Listing.objects.create(
            app_user=self.seller,
            title="WebSocket test listing",
            status=Listing.Status.ACTIVE,
        )
        self.conversation = Conversation.objects.create(
            listing=listing,
            buyer=self.buyer,
            seller=self.seller,
        )
        _, self.token = AuthToken.objects.create(self.buyer)
        _, self.seller_token = AuthToken.objects.create(self.seller)
        _, self.other_token = AuthToken.objects.create(self.other)

    async def test_participant_connects_and_receives_message_event(self):
        communicator = WebsocketCommunicator(
            application,
            f"/ws/api/messaging/conversations/{self.conversation.pk}/",
            headers=[(b"authorization", f"Token {self.seller_token}".encode())],
        )
        connected, _ = await communicator.connect()
        self.assertTrue(connected)

        status_code = await self.post_message_over_rest()
        self.assertEqual(status_code, 201)
        event = await communicator.receive_json_from()
        self.assertEqual(event["type"], "message")
        self.assertEqual(event["message"]["text"], "Realtime works")
        await communicator.disconnect()

    @database_sync_to_async
    def post_message_over_rest(self):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Token {self.token}")
        response = client.post(
            f"/api/messaging/conversations/{self.conversation.pk}/messages/",
            {"text": "Realtime works"},
            format="json",
        )
        return response.status_code

    async def test_non_participant_is_rejected(self):
        communicator = WebsocketCommunicator(
            application,
            f"/ws/api/messaging/conversations/{self.conversation.pk}/",
            headers=[(b"authorization", f"Token {self.other_token}".encode())],
        )
        connected, close_code = await communicator.connect()
        self.assertFalse(connected)
        self.assertEqual(close_code, 4403)

    async def test_missing_token_is_rejected(self):
        communicator = WebsocketCommunicator(
            application,
            f"/ws/api/messaging/conversations/{self.conversation.pk}/",
        )
        connected, close_code = await communicator.connect()
        self.assertFalse(connected)
        self.assertEqual(close_code, 4401)
