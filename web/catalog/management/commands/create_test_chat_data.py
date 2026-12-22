import secrets

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from accounts.models import AppUserProfile
from catalog.models import City, Listing, ListingPhoto, MaterialType


TEST_USERS = (
    {
        "username": "sandstream_test_seller",
        "email": "seller@sandstream.test",
        "first_name": "Тестовый продавец",
        "label": "Продавец",
    },
    {
        "username": "sandstream_test_buyer",
        "email": "buyer@sandstream.test",
        "first_name": "Тестовый покупатель",
        "label": "Покупатель",
    },
)

TEST_LISTINGS = (
    {
        "title": "[CHAT TEST] Песок карьерный — Гатчина",
        "material_id": 1,
        "city_id": 2,
        "description": "Тестовое объявление Android-продавца для проверки переписки.",
        "price": "1500.00",
        "price_unit": "за м³",
        "quantity": "20",
        "quantity_unit": "м³",
        "address": "Гатчина",
        "photo": "listings/26/12/sand_yellow_quarry.jpg",
    },
    {
        "title": "[CHAT TEST] Щебень гранитный — Санкт-Петербург",
        "material_id": 5,
        "city_id": 1,
        "description": "Тестовое объявление Android-продавца для проверки переписки.",
        "price": "2800.00",
        "price_unit": "за т",
        "quantity": "10",
        "quantity_unit": "т",
        "address": "Санкт-Петербург",
        "photo": "listings/26/12/crushed_stone_gray_pile.jpg",
    },
    {
        "title": "[CHAT TEST] Плодородный грунт — Всеволожск",
        "material_id": 14,
        "city_id": 3,
        "description": "Тестовое объявление Android-продавца для проверки переписки.",
        "price": "900.00",
        "price_unit": "за м³",
        "quantity": "15",
        "quantity_unit": "м³",
        "address": "Всеволожск",
        "photo": "listings/26/12/brown_soil.jpg",
    },
)


class Command(BaseCommand):
    help = (
        "Создаёт отдельные тестовые Android-аккаунты и объявления "
        "для проверки чата."
    )

    @transaction.atomic
    def handle(self, *args, **options):
        User = get_user_model()
        credentials = []
        users = {}

        for spec in TEST_USERS:
            username = spec["username"]
            email = spec["email"]

            user = User.objects.filter(username=username).first()
            profile_by_email = (
                AppUserProfile.objects.select_related("user")
                .filter(email__iexact=email)
                .first()
            )

            if profile_by_email and (
                user is None or profile_by_email.user_id != user.pk
            ):
                raise CommandError(
                    f"Email {email} уже принадлежит другой учётной записи."
                )

            if user is not None:
                if user.is_staff or user.is_superuser:
                    raise CommandError(
                        f"Тестовый пользователь {username} неожиданно имеет "
                        "административные права; остановка без изменений."
                    )
                if user.email and user.email.strip().lower() != email:
                    raise CommandError(
                        f"У пользователя {username} уже другой email."
                    )
                if not user.email:
                    user.email = email
                user.is_active = True
                user.save(update_fields=["email", "is_active"])
                password = None
            else:
                if User.objects.filter(email__iexact=email).exists():
                    raise CommandError(
                        f"Email {email} уже используется другой учётной записью."
                    )
                password = secrets.token_urlsafe(18)
                user = User.objects.create_user(
                    username=username,
                    email=email,
                    password=password,
                    first_name=spec["first_name"],
                    is_active=True,
                    is_staff=False,
                    is_superuser=False,
                )
                credentials.append((spec["label"], email, password))

            profile, _ = AppUserProfile.objects.get_or_create(
                user=user,
                defaults={"email": email},
            )
            if profile.email.strip().lower() != email:
                raise CommandError(
                    f"Профиль {username} связан с другим email."
                )
            users[username] = user

        seller = users["sandstream_test_seller"]
        buyer = users["sandstream_test_buyer"]
        if seller.pk == buyer.pk:
            raise CommandError("Продавец и покупатель должны быть разными аккаунтами.")

        now = timezone.now()
        created_count = 0
        updated_count = 0

        for spec in TEST_LISTINGS:
            try:
                material = MaterialType.objects.get(
                    pk=spec["material_id"],
                    is_active=True,
                )
                city = City.objects.get(
                    pk=spec["city_id"],
                    is_active=True,
                )
            except (MaterialType.DoesNotExist, City.DoesNotExist) as exc:
                raise CommandError(
                    "Не найдены активные материалы или города для тестовых "
                    "объявлений. Проверьте справочники перед повторным запуском."
                ) from exc

            listing, created = Listing.objects.update_or_create(
                app_user=seller,
                title=spec["title"],
                defaults={
                    "seller": None,
                    "material_type": material,
                    "city": city,
                    "material_raw": material.name,
                    "city_raw": city.name,
                    "description": spec["description"],
                    "price": spec["price"],
                    "price_unit": spec["price_unit"],
                    "quantity": spec["quantity"],
                    "quantity_unit": spec["quantity_unit"],
                    "status": Listing.Status.ACTIVE,
                    "contact_name": seller.first_name,
                    "contact_phone": "+7 (900) 000-00-01",
                    "address": spec["address"],
                    "published_at": now,
                },
            )
            if created:
                created_count += 1
            else:
                updated_count += 1

            if listing.seller_id is not None or listing.app_user_id != seller.pk:
                raise CommandError(
                    f"Неверный владелец тестового объявления {listing.pk}."
                )

            ListingPhoto.objects.update_or_create(
                listing=listing,
                position=0,
                defaults={"image": spec["photo"]},
            )

        self.stdout.write(self.style.SUCCESS(
            "Тестовые данные готовы: "
            f"аккаунтов Android — {len(users)}, "
            f"объявлений создано — {created_count}, "
            f"объявлений обновлено — {updated_count}."
        ))
        self.stdout.write(f"Продавец: {seller.email}")
        self.stdout.write(f"Покупатель: {buyer.email}")

        if credentials:
            self.stdout.write(self.style.WARNING(
                "Сохраните пароли сейчас: повторный запуск их не показывает."
            ))
            for label, email, password in credentials:
                self.stdout.write(f"{label}: {email} / {password}")
        else:
            self.stdout.write(
                "Оба аккаунта уже существовали; пароли не изменялись."
            )
