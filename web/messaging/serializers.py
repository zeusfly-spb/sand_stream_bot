from rest_framework import serializers

from messaging.models import Conversation, Message, PushDevice


class MessageCreateSerializer(serializers.Serializer):
    text = serializers.CharField(max_length=4000, trim_whitespace=True)

    def validate_text(self, value):
        if not value:
            raise serializers.ValidationError("Сообщение не может быть пустым.")
        return value


class MessageSerializer(serializers.ModelSerializer):
    author_id = serializers.IntegerField(read_only=True)
    author_first_name = serializers.CharField(source="author.first_name", read_only=True)
    author_last_name = serializers.CharField(source="author.last_name", read_only=True)

    class Meta:
        model = Message
        fields = (
            "id",
            "conversation",
            "author_id",
            "author_first_name",
            "author_last_name",
            "text",
            "created_at",
            "read_at",
        )
        read_only_fields = fields


class ConversationListSerializer(serializers.ModelSerializer):
    listing_id = serializers.UUIDField(source="listing.id", read_only=True)
    listing_title = serializers.CharField(source="listing.title", read_only=True)
    other_user = serializers.SerializerMethodField()
    last_message = serializers.SerializerMethodField()
    unread_count = serializers.SerializerMethodField()

    class Meta:
        model = Conversation
        fields = (
            "id",
            "listing_id",
            "listing_title",
            "other_user",
            "last_message",
            "unread_count",
            "created_at",
            "updated_at",
            "last_message_at",
        )
        read_only_fields = fields

    def get_other_user(self, obj):
        request = self.context["request"]
        user = obj.seller if obj.buyer_id == request.user.pk else obj.buyer
        return {
            "id": user.pk,
            "first_name": user.first_name,
            "last_name": user.last_name,
        }

    def get_last_message(self, obj):
        messages = getattr(obj, "latest_messages", None)
        message = messages[0] if messages else None
        if message is None:
            return None
        return {
            "id": message.pk,
            "author_id": message.author_id,
            "text": message.text,
            "created_at": message.created_at,
        }

    def get_unread_count(self, obj):
        return getattr(obj, "unread_count", 0)


class PushDeviceSerializer(serializers.ModelSerializer):
    class Meta:
        model = PushDevice
        fields = ("token", "platform")
        extra_kwargs = {"token": {"validators": []}}
