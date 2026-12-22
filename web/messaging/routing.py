from django.urls import path

from messaging.consumers import ConversationConsumer

websocket_urlpatterns = [
    path(
        "ws/api/messaging/conversations/<int:conversation_id>/",
        ConversationConsumer.as_asgi(),
    ),
]
