
from decimal import Decimal
from io import BytesIO

from asgiref.sync import sync_to_async
from django.core.files.base import ContentFile
from PIL import Image, UnidentifiedImageError
from django.db import transaction
from django.utils import timezone

from accounts.models import TelegramUser
from catalog.models import City, Listing, ListingPhoto, MaterialType

MAX_LISTING_PHOTOS = 5
MAX_LISTING_PHOTO_SIZE = 10 * 1024 * 1024
ALLOWED_PHOTO_FORMATS = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}

UNIT_LABELS = {
    "m3": "м³",
    "ton": "т",
    "kg": "кг",
    "bag": "меш.",
    "pcs": "шт.",
}


def _create_listing(
    data: dict,
    telegram_user_data: dict,
    photos: list[bytes] | None = None,
) -> str:
    """Создаёт пользователя и объявление. Возвращает UUID строкой."""
    with transaction.atomic():
        telegram_user, _ = TelegramUser.objects.update_or_create(
            telegram_id=telegram_user_data["telegram_id"],
            defaults={
                "username": telegram_user_data.get("username") or "",
                "first_name": telegram_user_data.get("first_name") or "",
                "last_name": telegram_user_data.get("last_name") or "",
            },
        )

        material_id = data.get("material_id")

        material = MaterialType.objects.filter(
            pk=material_id,
            is_active=True,
        ).first()

        if material is None:
            raise ValueError(
                "Выбранный материал больше не доступен. "
                "Выберите другой материал."
            )

        unit_label = UNIT_LABELS[data["unit"]]

        city = None
        city_id = data.get("city_id")
        if city_id is not None:
            city = City.objects.filter(id=city_id, is_active=True).first()
        if city is None and data.get("city"):
            city = City.objects.filter(name__iexact=data["city"]).first()

        city_raw = data.get("city") or (city.name if city else "")

        listing = Listing.objects.create(
            seller=telegram_user,
            material_type=material,
            material_raw=data["material_name"],
            city=city,
            city_raw=city_raw,
            title=data["title"],
            description=data.get("description", ""),
            address=data.get("address", ""),
            latitude=data.get("latitude"),
            longitude=data.get("longitude"),
            quantity=data["quantity"],
            price=Decimal(data["price"]),
            price_unit=f"за {unit_label}",
            quantity_unit=unit_label,
            status=Listing.Status.ACTIVE,
            contact_name=telegram_user.first_name or "",
            contact_phone=telegram_user.phone or "",
            published_at=timezone.now(),
        )

        photos = photos or []
        if len(photos) > MAX_LISTING_PHOTOS:
            raise ValueError("Можно добавить не более 5 фотографий.")
        validated_photos = []
        for image_data in photos:
            if len(image_data) > MAX_LISTING_PHOTO_SIZE:
                raise ValueError("Размер одной фотографии не должен превышать 10 МБ.")
            try:
                with Image.open(BytesIO(image_data)) as image:
                    image_format = image.format
                    image.verify()
            except (UnidentifiedImageError, OSError, ValueError):
                raise ValueError("Одна из фотографий повреждена или имеет неверный формат.")
            extension = ALLOWED_PHOTO_FORMATS.get(image_format)
            if extension is None:
                raise ValueError("Допустимые форматы фотографий: JPEG, PNG и WebP.")
            validated_photos.append((image_data, extension))

        for position, (image_data, extension) in enumerate(validated_photos):
            ListingPhoto.objects.create(
                listing=listing,
                image=ContentFile(image_data, name=f"telegram_{position + 1}.{extension}"),
                position=position,
            )

        return str(listing.id)


async def create_listing(
    data: dict,
    telegram_user_data: dict,
    photos: list[bytes] | None = None,
) -> str:
    """Создаёт объявление через Django ORM."""
    return await sync_to_async(_create_listing, thread_sensitive=True)(
        data, telegram_user_data, photos
    )
