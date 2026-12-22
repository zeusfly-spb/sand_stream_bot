from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer

from messaging.models import Conversation


@database_sync_to_async
def user_can_access_conversation(user, conversation_id):
    return Conversation.objects.filter(pk=conversation_id).filter(
        buyer=user
    ).exists() or Conversation.objects.filter(pk=conversation_id, seller=user).exists()


class ConversationConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        user = self.scope.get("user")
        if not user or user.is_anonymous:
            await self.close(code=4401)
            return

        try:
            self.conversation_id = int(self.scope["url_route"]["kwargs"]["conversation_id"])
        except (KeyError, TypeError, ValueError):
            await self.close(code=4400)
            return

        if not await user_can_access_conversation(user, self.conversation_id):
            await self.close(code=4403)
            return

        self.group_name = f"conversation_{self.conversation_id}"
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        group_name = getattr(self, "group_name", None)
        if group_name:
            await self.channel_layer.group_discard(group_name, self.channel_name)

    async def chat_message(self, event):
        await self.send_json({
            "type": "message",
            "message": event["message"],
        })
