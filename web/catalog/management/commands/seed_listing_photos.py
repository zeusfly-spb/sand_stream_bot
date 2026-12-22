"""Заполняет объявления тестовыми фотографиями из web/test_assets/listing_photos.

По умолчанию работает в режиме предварительного просмотра.
Для фактической загрузки требуется флаг --apply.

Пример:
    python manage.py seed_listing_photos
    python manage.py seed_listing_photos --apply
    python manage.py seed_listing_photos --apply --photos-per-listing 2 --limit 5
"""
from pathlib import Path

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from catalog.models import Listing, ListingPhoto


PHOTO_DIR = Path(__file__).resolve().parents[3] / "test_assets" / "listing_photos"

# Ключевые слова проверяются по названию материала и объявления.
# Файлы могут повторно использоваться в разных объявлениях.
PHOTO_MAP = {
    "sand_yellow_quarry.jpg": ("песок", "пгс", "опгс"),
    "screening_sand_gray.jpg": ("песок", "отсев"),
    "sand_stockpile.jpg": ("песок", "пгс", "опгс"),
    "crushed_stone_gray_pile.jpg": ("щебень", "гранит"),
    "crushed_stone_large.jpg": ("щебень", "гранит"),
    "black_crushed_stone.jpg": ("щебень", "асфальт"),
    "rounded_gravel_closeup.jpg": ("гравий", "пгс", "опгс"),
    "red_gravel.jpg": ("гравий", "щебень"),
    "limestone_chips.jpg": ("известняк", "щебень"),
    "brown_soil.jpg": ("грунт", "чернозём", "земля"),
    "concrete_rubble.jpg": ("бой кирпича", "бой бетона", "кирпич", "бетон"),
"mixed_gravel_hand.jpg": ("гравий", "щебень", "пгс", "опгс"),
    "expanded_clay.jpg": ("керамзит",),
    "peat.jpg": ("торф",),
    "telegram_bot_development.jpg": ("бот", "разработ", "telegram", "услуг"),
    "glass_sheets.jpg": ("стекло",),
    "manure.jpg": ("навоз",),
    "lumber.jpg": ("брус", "древесина", "пиломатериал"),
    "cement_m500.jpg": ("цемент",),
    "test_listing.jpg": ("test", "тест"),
}


class Command(BaseCommand):
    help = "Добавляет тестовые фотографии объявлениям без фотографий"

    def add_arguments(self, parser):
        parser.add_argument(
            "--apply",
            action="store_true",
            help="Сохранить фотографии. Без этого флага выполняется только предварительный просмотр.",
        )
        parser.add_argument(
            "--photos-per-listing",
            type=int,
            default=3,
            choices=range(1, 6),
            metavar="{1,2,3,4,5}",
            help="Количество фотографий на объявление (по умолчанию: 3, максимум: 5).",
        )
        parser.add_argument(
            "--limit",
            type=int,
            default=None,
            help="Ограничить количество объявлений для тестового запуска.",
        )
        parser.add_argument(
            "--include-existing",
            action="store_true",
            help="Добавлять фото и в объявления, где фотографии уже есть (с учётом лимита 5).",
        )

    def handle(self, *args, **options):
        if not PHOTO_DIR.is_dir():
            raise CommandError(
                f"Не найдена папка с тестовыми фотографиями: {PHOTO_DIR}\n"
                "Распакуйте sandstream_test_photos.zip в эту папку."
            )

        available = {
            filename: PHOTO_DIR / filename
            for filename in PHOTO_MAP
            if (PHOTO_DIR / filename).is_file()
        }
        if not available:
            raise CommandError(f"В папке нет ни одного ожидаемого JPG-файла: {PHOTO_DIR}")

        listings = Listing.objects.prefetch_related("photos").order_by("created_at")
        plans = []
        skipped_existing = 0
        skipped_unmatched = 0

        for listing in listings:
            current_count = listing.photos.count()
            if current_count and not options["include_existing"]:
                skipped_existing += 1
                continue

            material = listing.material_type.name if listing.material_type else ""
            search_text = f"{material} {listing.material_raw} {listing.title}".lower()
            matching = [
                filename
                for filename, keywords in PHOTO_MAP.items()
                if filename in available and any(word in search_text for word in keywords)
            ]

            if not matching:
                skipped_unmatched += 1
                continue

            slots = min(options["photos_per_listing"], 5 - current_count)
            if slots <= 0:
                continue

            # Повторяем подходящие изображения по кругу, если нужно больше снимков.
            selected = [matching[index % len(matching)] for index in range(slots)]
            plans.append((listing, selected, current_count))

            if options["limit"] and len(plans) >= options["limit"]:
                break

        mode = "ЗАПИСЬ" if options["apply"] else "ПРЕДПРОСМОТР"
        self.stdout.write(self.style.WARNING(f"Режим: {mode}"))
        self.stdout.write(f"Папка фотографий: {PHOTO_DIR}")
        self.stdout.write(f"Найдено подходящих объявлений: {len(plans)}")

        created = 0
        for listing, filenames, start_position in plans:
            self.stdout.write(f"\n{listing.title} [{listing.pk}]")
            for offset, filename in enumerate(filenames):
                self.stdout.write(f"  {start_position + offset}: {filename}")

            if not options["apply"]:
                continue

            with transaction.atomic():
                for offset, filename in enumerate(filenames):
                    source = available[filename]
                    photo = ListingPhoto(
                        listing=listing,
                        position=start_position + offset,
                    )
                    photo.image.save(
                        source.name,
                        ContentFile(source.read_bytes()),
                        save=False,
                    )
                    photo.save()
                    created += 1

        self.stdout.write("")
        self.stdout.write(f"Пропущено объявлений с уже имеющимися фото: {skipped_existing}")
        self.stdout.write(f"Пропущено объявлений без подходящего материала: {skipped_unmatched}")

        if options["apply"]:
            self.stdout.write(self.style.SUCCESS(f"Готово. Создано фотографий: {created}"))
        else:
            self.stdout.write(self.style.WARNING(
                "Ничего не изменено. Для загрузки повторите команду с флагом --apply."
            ))
