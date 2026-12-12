from django.db import transaction
from PIL import Image, UnidentifiedImageError
from rest_framework import serializers

from catalog.models import City, Listing, ListingPhoto, MaterialType


MAX_LISTING_PHOTOS = 5
MAX_LISTING_PHOTO_SIZE = 10 * 1024 * 1024
ALLOWED_LISTING_PHOTO_FORMATS = {"JPEG", "PNG", "WEBP"}


class ListingPhotoImageField(serializers.ImageField):
    """Проверяет размер и фактический формат загружаемого изображения."""

    def to_internal_value(self, data):
        image = super().to_internal_value(data)

        if image.size > MAX_LISTING_PHOTO_SIZE:
            raise serializers.ValidationError(
                "Размер одного изображения не должен превышать 10 МБ."
            )

        try:
            image.seek(0)
            with Image.open(image) as opened_image:
                image_format = opened_image.format
                opened_image.verify()
        except (UnidentifiedImageError, OSError, ValueError):
            raise serializers.ValidationError(
                "Файл не является корректным изображением."
            )
        finally:
            image.seek(0)

        if image_format not in ALLOWED_LISTING_PHOTO_FORMATS:
            raise serializers.ValidationError(
                "Допустимые форматы изображений: JPEG, PNG и WebP."
            )

        return image


class MultipleListingPhotosField(serializers.ListField):
    """Принимает повторяющееся multipart-поле photos."""

    def __init__(self, **kwargs):
        kwargs.setdefault("child", ListingPhotoImageField())
        kwargs.setdefault("required", False)
        kwargs.setdefault("allow_empty", True)
        kwargs.setdefault("max_length", MAX_LISTING_PHOTOS)
        super().__init__(**kwargs)

    def get_value(self, dictionary):
        if hasattr(dictionary, "getlist"):
            values = dictionary.getlist(self.field_name)
            if values:
                return values
        return super().get_value(dictionary)


class ListingPhotoUploadSerializer(serializers.Serializer):
    """Валидирует набор фотографий для одного объявления."""

    photos = MultipleListingPhotosField()


class ListingWriteSerializer(serializers.ModelSerializer):
    """Поля, которые Android-клиент может передавать при создании и изменении объявления."""

    material_type_id = serializers.PrimaryKeyRelatedField(
        source="material_type",
        queryset=MaterialType.objects.filter(is_active=True),
        required=False,
        allow_null=True,
    )
    city_id = serializers.PrimaryKeyRelatedField(
        source="city",
        queryset=City.objects.filter(is_active=True),
        required=False,
        allow_null=True,
    )

    class Meta:
        model = Listing
        fields = (
            "title",
            "description",
            "material_type_id",
            "city_id",
            "material_raw",
            "city_raw",
            "price",
            "price_unit",
            "quantity",
            "quantity_unit",
            "contact_name",
            "contact_phone",
            "address",
            "latitude",
            "longitude",
        )


class ListingCreateSerializer(ListingWriteSerializer):
    """Создаёт объявление вместе с необязательной галереей фотографий."""

    photos = MultipleListingPhotosField(write_only=True)

    class Meta(ListingWriteSerializer.Meta):
        fields = ListingWriteSerializer.Meta.fields + ("photos",)

    def create(self, validated_data):
        photos = validated_data.pop("photos", [])

        with transaction.atomic():
            listing = super().create(validated_data)
            for position, image in enumerate(photos):
                ListingPhoto.objects.create(
                    listing=listing,
                    image=image,
                    position=position,
                )

        return listing
