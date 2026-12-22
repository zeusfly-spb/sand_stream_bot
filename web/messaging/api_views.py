from django.db import transaction
from django.db.models import Count, Prefetch, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from catalog.models import Listing
from messaging.models import Conversation, Message
from messaging.serializers import (
    ConversationListSerializer,
    MessageCreateSerializer,
    MessageSerializer,
)


def conversation_queryset(user):
    return (
        Conversation.objects.filter(Q(buyer=user) | Q(seller=user))
        .select_related("listing", "buyer", "seller")
        .annotate(
            unread_count=Count(
                "messages",
                filter=Q(messages__read_at__isnull=True) & ~Q(messages__author=user),
            )
        )
        .prefetch_related(
            Prefetch(
                "messages",
                queryset=Message.objects.select_related("author").order_by("-created_at", "-pk")[:1],
                to_attr="latest_messages",
            )
        )
        .order_by("-updated_at", "-created_at")
    )


def get_user_conversation(user, conversation_id):
    return get_object_or_404(
        Conversation.objects.select_related("listing", "buyer", "seller"),
        Q(buyer=user) | Q(seller=user),
        pk=conversation_id,
    )


class ConversationListView(APIView):
    """Список диалогов текущего Android-пользователя."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        queryset = conversation_queryset(request.user)
        serializer = ConversationListSerializer(
            queryset,
            many=True,
            context={"request": request},
        )
        return Response(serializer.data)


class ListingConversationView(APIView):
    """Идемпотентно открывает или создаёт диалог по Android-объявлению."""

    permission_classes = [IsAuthenticated]

    def post(self, request, listing_id):
        with transaction.atomic():
            listing = get_object_or_404(
                Listing.objects.select_for_update(),
                pk=listing_id,
            )

            if listing.app_user_id is None:
                return Response(
                    {"detail": "Переписка доступна только по объявлениям пользователей приложения."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if listing.app_user_id == request.user.pk:
                return Response(
                    {"detail": "Нельзя начать переписку с самим собой."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            conversation = Conversation.objects.filter(
                listing=listing,
                buyer=request.user,
            ).first()

            created = False
            if conversation is None:
                if listing.status != Listing.Status.ACTIVE:
                    return Response(
                        {"detail": "Нельзя начать переписку по неактивному объявлению."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                conversation, created = Conversation.objects.get_or_create(
                    listing=listing,
                    buyer=request.user,
                    defaults={"seller_id": listing.app_user_id},
                )

        conversation = conversation_queryset(request.user).get(pk=conversation.pk)
        data = ConversationListSerializer(
            conversation,
            context={"request": request},
        ).data
        return Response(
            data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class ConversationMessagesView(APIView):
    """Чтение истории и отправка текстовых сообщений."""

    permission_classes = [IsAuthenticated]
    default_page_size = 50
    max_page_size = 100

    def get(self, request, conversation_id):
        conversation = get_user_conversation(request.user, conversation_id)
        queryset = Message.objects.filter(
            conversation=conversation
        ).select_related("author")

        before = request.query_params.get("before")
        if before:
            before_datetime = parse_datetime(before)
            if before_datetime is None:
                return Response(
                    {"before": ["Передайте корректную дату ISO 8601."]},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            queryset = queryset.filter(created_at__lt=before_datetime)

        try:
            page_size = int(request.query_params.get("limit", self.default_page_size))
        except (TypeError, ValueError):
            return Response(
                {"limit": ["Размер страницы должен быть числом."]},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if page_size < 1:
            return Response(
                {"limit": ["Размер страницы должен быть больше нуля."]},
                status=status.HTTP_400_BAD_REQUEST,
            )
        page_size = min(page_size, self.max_page_size)

        messages = list(queryset.order_by("-created_at", "-pk")[:page_size])
        messages.reverse()
        serializer = MessageSerializer(messages, many=True)
        return Response(serializer.data)

    def post(self, request, conversation_id):
        conversation = get_user_conversation(request.user, conversation_id)
        serializer = MessageCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        with transaction.atomic():
            message = Message.objects.create(
                conversation=conversation,
                author=request.user,
                text=serializer.validated_data["text"],
            )
            Conversation.objects.filter(pk=conversation.pk).update(
                last_message_at=message.created_at,
                updated_at=message.created_at,
            )

        return Response(
            MessageSerializer(message).data,
            status=status.HTTP_201_CREATED,
        )


class ConversationReadView(APIView):
    """Помечает входящие сообщения диалога прочитанными."""

    permission_classes = [IsAuthenticated]

    def post(self, request, conversation_id):
        conversation = get_user_conversation(request.user, conversation_id)
        now = timezone.now()
        updated_count = Message.objects.filter(
            conversation=conversation,
            read_at__isnull=True,
        ).exclude(author=request.user).update(read_at=now)
        return Response({"marked_read": updated_count})
