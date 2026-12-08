from rest_framework import serializers

from catalog.models import City, Listing, MaterialType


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
