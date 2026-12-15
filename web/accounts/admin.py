from django.contrib import admin

from .models import AppUserProfile, TelegramUser


@admin.register(TelegramUser)
class TelegramUserAdmin(admin.ModelAdmin):
    list_display = (
        "telegram_id",
        "username",
        "first_name",
        "last_name",
        "role",
        "is_blocked",
        "created_at",
    )

    list_filter = ("role", "is_blocked")
    search_fields = (
        "telegram_id",
        "username",
        "first_name",
        "last_name",
        "phone",
    )

    readonly_fields = ("created_at", "updated_at")
    ordering = ("-created_at",)


@admin.register(AppUserProfile)
class AppUserProfileAdmin(admin.ModelAdmin):
    list_display = ("email", "user", "phone", "created_at")
    search_fields = ("email", "user__first_name", "user__last_name", "phone")
    readonly_fields = ("created_at", "updated_at")
    ordering = ("-created_at",)
