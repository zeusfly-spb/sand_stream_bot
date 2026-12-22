from django.conf import settings
from django.db import models
from django.db.models import F, Q

from catalog.models import Listing


class Conversation(models.Model):
    """Переписка покупателя с владельцем Android-объявления."""

    listing = models.ForeignKey(
        Listing,
        on_delete=models.CASCADE,
        related_name="conversations",
        verbose_name="Объявление",
    )
    buyer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="buyer_conversations",
        verbose_name="Покупатель",
    )
    seller = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="seller_conversations",
        verbose_name="Продавец",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    last_message_at = models.DateTimeField(null=True, blank=True, db_index=True)

    class Meta:
        verbose_name = "диалог"
        verbose_name_plural = "Диалоги"
        ordering = ("-last_message_at", "-created_at")
        constraints = [
            models.UniqueConstraint(
                fields=("listing", "buyer"),
                name="unique_listing_buyer_conversation",
            ),
            models.CheckConstraint(
                condition=~Q(buyer=F("seller")),
                name="conversation_buyer_differs_from_seller",
            ),
        ]
        indexes = [
            models.Index(fields=("buyer", "-updated_at"), name="msg_buyer_updated_idx"),
            models.Index(fields=("seller", "-updated_at"), name="msg_seller_updated_idx"),
        ]

    def __str__(self):
        return f"Диалог по объявлению {self.listing_id}: {self.buyer_id} / {self.seller_id}"


class Message(models.Model):
    """Текстовое сообщение внутри диалога."""

    conversation = models.ForeignKey(
        Conversation,
        on_delete=models.CASCADE,
        related_name="messages",
        verbose_name="Диалог",
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="sent_messages",
        verbose_name="Автор",
    )
    text = models.TextField("Текст", max_length=4000)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    read_at = models.DateTimeField("Прочитано", null=True, blank=True)

    class Meta:
        verbose_name = "сообщение"
        verbose_name_plural = "Сообщения"
        ordering = ("created_at",)
        indexes = [
            models.Index(
                fields=("conversation", "created_at"),
                name="msg_conversation_created_idx",
            ),
        ]

    def __str__(self):
        return f"Сообщение #{self.pk} в диалоге {self.conversation_id}"


class PushDevice(models.Model):
    """FCM token bound to an authenticated Android account."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="push_devices",
        verbose_name="Пользователь",
    )
    token = models.CharField("FCM-токен", max_length=512, unique=True)
    platform = models.CharField("Платформа", max_length=20, default="android")
    is_active = models.BooleanField("Активно", default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "устройство для push"
        verbose_name_plural = "Устройства для push"
        indexes = [models.Index(fields=("user", "is_active"), name="msg_push_user_active_idx")]

    def __str__(self):
        return f"{self.user_id}: {self.platform} ({self.pk})"
