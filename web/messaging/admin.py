from django.contrib import admin

from messaging.models import Conversation, Message


class MessageInline(admin.TabularInline):
    model = Message
    extra = 0
    readonly_fields = ("author", "text", "created_at", "read_at")
    can_delete = False


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ("id", "listing", "buyer", "seller", "created_at", "last_message_at")
    list_select_related = ("listing", "buyer", "seller")
    search_fields = ("listing__title", "buyer__email", "seller__email")
    inlines = (MessageInline,)


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ("id", "conversation", "author", "created_at", "read_at")
    list_select_related = ("conversation", "author")
    search_fields = ("text", "author__email")
    readonly_fields = ("conversation", "author", "text", "created_at", "read_at")
