from django.contrib import admin

from messaging.models import Conversation, Message, PushDevice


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


@admin.register(PushDevice)
class PushDeviceAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "platform", "is_active", "updated_at")
    list_select_related = ("user",)
    search_fields = ("user__email", "user__username")
    readonly_fields = ("user", "token", "platform", "created_at", "updated_at")
