from django.conf import settings
from django.db import models


class TelegramUser(models.Model):
    """Пользователь Telegram."""

    class Role(models.TextChoices):
        USER = "user", "Пользователь"
        ADMIN = "admin", "Администратор"
        OWNER = "owner", "Поставщик"

    telegram_id = models.BigIntegerField(
        unique=True,
        verbose_name="Telegram ID",
    )

    username = models.CharField(
        max_length=100,
        blank=True,
        verbose_name="Username",
    )

    first_name = models.CharField(
        max_length=150,
        blank=True,
        verbose_name="Имя",
    )

    last_name = models.CharField(
        max_length=150,
        blank=True,
        verbose_name="Фамилия",
    )

    phone = models.CharField(
        max_length=30,
        blank=True,
        verbose_name="Телефон",
    )

    # role = models.CharField(
    #     max_length=20,
    #     choices=Role.choices,
    #     default=Role.USER,
    #     db_index=True,
    #     verbose_name="Роль",
    # )

    role = models.CharField("роль", max_length=20, choices=Role.choices, default=Role.USER)


    is_blocked = models.BooleanField(
        default=False,
        verbose_name="Заблокирован",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Дата регистрации",
    )

    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name="Последнее обновление",
    )

    class Meta:
        verbose_name = "Пользователь Telegram"
        verbose_name_plural = "Пользователи Telegram"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.first_name} ({self.telegram_id})"


class AppUserProfile(models.Model):
    """Дополнительные данные пользователя Android-приложения."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="app_profile",
        verbose_name="Пользователь",
    )
    email = models.EmailField(
        max_length=254,
        unique=True,
        verbose_name="Email для входа",
    )
    phone = models.CharField(
        max_length=32,
        blank=True,
        verbose_name="Телефон",
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Дата регистрации",
    )
    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name="Последнее обновление",
    )

    def save(self, *args, **kwargs):
        self.email = self.email.strip().lower()
        super().save(*args, **kwargs)

    class Meta:
        verbose_name = "Профиль пользователя приложения"
        verbose_name_plural = "Профили пользователей приложения"
        ordering = ["-created_at"]

    def __str__(self):
        return self.email
