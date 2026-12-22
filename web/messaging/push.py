import logging
import os
from functools import lru_cache

from django.conf import settings

from messaging.models import PushDevice


logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def _firebase_messaging():
    """Initialize Firebase Admin lazily; REST/WebSocket chat works without FCM setup."""
    credentials_path = getattr(settings, "FIREBASE_SERVICE_ACCOUNT_FILE", "")
    if not credentials_path or not os.path.isfile(credentials_path):
        return None

    try:
        import firebase_admin
        from firebase_admin import credentials, messaging

        if not firebase_admin._apps:
            firebase_admin.initialize_app(credentials.Certificate(credentials_path))
        return messaging
    except Exception:
        logger.exception("Firebase Admin initialization failed")
        return None


def send_new_message_push(message):
    conversation = message.conversation
    recipient = (
        conversation.seller
        if message.author_id == conversation.buyer_id
        else conversation.buyer
    )
    devices = list(
        PushDevice.objects.filter(user=recipient, is_active=True).only("id", "token")
    )
    if not devices:
        return

    messaging = _firebase_messaging()
    if messaging is None:
        logger.info("FCM is not configured; skipped push for conversation %s", conversation.pk)
        return

    sender_name = message.author.get_full_name().strip() or message.author.get_username()
    notification = messaging.MulticastMessage(
        tokens=[device.token for device in devices],
        # Data-only delivery lets the app create a notification with a deep link
        # consistently in foreground and background.
        data={
            "type": "chat_message",
            "title": sender_name[:120],
            "body": message.text[:180],
            "conversation_id": str(conversation.pk),
            "listing_id": str(conversation.listing_id),
            "listing_title": conversation.listing.title[:120],
        },
        android=messaging.AndroidConfig(priority="high"),
    )

    try:
        response = messaging.send_each_for_multicast(notification)
    except Exception:
        logger.exception("FCM delivery failed for conversation %s", conversation.pk)
        return

    invalid_ids = []
    for device, result in zip(devices, response.responses):
        if not result.success and result.exception:
            code = getattr(result.exception, "code", "")
            if code in {
                "messaging/registration-token-not-registered",
                "messaging/invalid-registration-token",
            }:
                invalid_ids.append(device.pk)
    if invalid_ids:
        PushDevice.objects.filter(pk__in=invalid_ids).update(is_active=False)
