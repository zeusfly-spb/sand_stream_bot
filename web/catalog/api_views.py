import logging

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from catalog.models import Listing, ListingPhoto
from catalog.serializers import (
    ListingCreateSerializer,
    ListingPhotoUploadSerializer,
    ListingWriteSerializer,
    MAX_LISTING_PHOTOS,
)
from config.api_views import listing_to_dict


logger = logging.getLogger("django.request")


class ListingCollectionView(APIView):
    """Публичный каталог и создание объявления авторизованным пользователем."""

    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsAuthenticated()]
        return [AllowAny()]

    def get(self, request):
        queryset = Listing.objects.filter(status=Listing.Status.ACTIVE).select_related(
            "seller", "app_user", "material_type", "city"
        ).prefetch_related("photos")

        material_type = request.query_params.get("material_type")
        if material_type:
            queryset = queryset.filter(material_type_id=material_type)

        city = request.query_params.get("city")
        if city:
            queryset = queryset.filter(city_id=city)

        search = request.query_params.get("search")
        if search:
            queryset = queryset.filter(
                title__icontains=search
            ) | queryset.filter(description__icontains=search)

        return Response([listing_to_dict(item, request=request) for item in queryset])

    def post(self, request):
        stage = "parse_and_validate"
        try:
            serializer = ListingCreateSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)

            stage = "save_listing_and_photos"
            profile = getattr(request.user, "app_profile", None)
            listing = serializer.save(
                app_user=request.user,
                seller=None,
                status=Listing.Status.ACTIVE,
                published_at=timezone.now(),
                contact_name=(
                    serializer.validated_data.get("contact_name")
                    or request.user.get_full_name()
                ),
                contact_phone=(
                    serializer.validated_data.get("contact_phone")
                    or (profile.phone if profile else "")
                ),
            )

            stage = "serialize_response"
            response_data = listing_to_dict(listing, request=request)
            return Response(
                response_data,
                status=status.HTTP_201_CREATED,
            )
        except Exception:
            logger.exception(
                "Android listing creation failed: stage=%s user_id=%s content_type=%s",
                stage,
                getattr(request.user, "pk", None),
                request.content_type,
            )
            raise


class MyListingListView(APIView):
    """Список объявлений текущего Android-пользователя."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        queryset = Listing.objects.filter(
            app_user=request.user
        ).select_related(
            "seller", "app_user", "material_type", "city"
        ).prefetch_related("photos")

        return Response([listing_to_dict(item, request=request) for item in queryset])


class ListingDetailView(APIView):
    """Публичный просмотр и управление собственным Android-объявлением."""

    def get_permissions(self):
        if self.request.method in ("PATCH", "DELETE"):
            return [IsAuthenticated()]
        return [AllowAny()]

    def get_object(self, pk):
        return get_object_or_404(
            Listing.objects.select_related(
                "seller", "app_user", "material_type", "city"
            ).prefetch_related("photos"),
            pk=pk,
        )

    def get(self, request, pk):
        listing = self.get_object(pk)
        return Response(listing_to_dict(listing, request=request))

    def patch(self, request, pk):
        listing = get_object_or_404(
            Listing,
            pk=pk,
            app_user=request.user,
        )
        serializer = ListingWriteSerializer(
            listing,
            data=request.data,
            partial=True,
        )
        serializer.is_valid(raise_exception=True)
        listing = serializer.save()
        return Response(listing_to_dict(listing, request=request))

    def delete(self, request, pk):
        listing = get_object_or_404(
            Listing,
            pk=pk,
            app_user=request.user,
        )
        listing.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class ListingPhotoCollectionView(APIView):
    """Добавляет фотографии к собственному объявлению Android-пользователя."""

    permission_classes = [IsAuthenticated]
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def post(self, request, pk):
        serializer = ListingPhotoUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        photos = serializer.validated_data.get("photos", [])
        if not photos:
            return Response(
                {"photos": ["Добавьте хотя бы одну фотографию."]},
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            listing = get_object_or_404(
                Listing.objects.select_for_update(),
                pk=pk,
                app_user=request.user,
            )
            current_count = listing.photos.count()
            if current_count + len(photos) > MAX_LISTING_PHOTOS:
                return Response(
                    {"photos": ["В объявлении может быть не более 5 фотографий."]},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            for position, image in enumerate(photos, start=current_count):
                ListingPhoto.objects.create(
                    listing=listing,
                    image=image,
                    position=position,
                )

        listing = Listing.objects.prefetch_related("photos").get(pk=listing.pk)
        return Response(
            listing_to_dict(listing, request=request),
            status=status.HTTP_200_OK,
        )


class ListingPhotoDetailView(APIView):
    """Удаляет одну фотографию только из собственного объявления."""

    permission_classes = [IsAuthenticated]

    def delete(self, request, pk, photo_id):
        with transaction.atomic():
            listing = get_object_or_404(
                Listing.objects.select_for_update(),
                pk=pk,
                app_user=request.user,
            )
            photo = get_object_or_404(
                ListingPhoto.objects.select_for_update(),
                pk=photo_id,
                listing=listing,
            )
            storage = photo.image.storage
            image_name = photo.image.name
            photo.delete()

            remaining_photos = list(
                listing.photos.order_by("position", "created_at")
            )
            for position, remaining_photo in enumerate(remaining_photos):
                remaining_photo.position = position
            ListingPhoto.objects.bulk_update(remaining_photos, ["position"])

            if image_name:
                transaction.on_commit(lambda: storage.delete(image_name))

        return Response(status=status.HTTP_204_NO_CONTENT)


class ListingPhotoOrderView(APIView):
    """Сохраняет порядок всех фотографий объявления по UUID."""

    permission_classes = [IsAuthenticated]

    def patch(self, request, pk):
        photo_ids = request.data.get("photo_ids")
        if not isinstance(photo_ids, list) or not all(
            isinstance(photo_id, str) for photo_id in photo_ids
        ):
            return Response(
                {"photo_ids": ["Ожидается массив UUID фотографий."]},
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            listing = get_object_or_404(
                Listing.objects.select_for_update(),
                pk=pk,
                app_user=request.user,
            )
            photos = list(
                listing.photos.select_for_update().order_by("position", "created_at")
            )
            current_ids = {str(photo.pk) for photo in photos}
            if (
                len(photo_ids) != len(current_ids)
                or len(set(photo_ids)) != len(photo_ids)
                or set(photo_ids) != current_ids
            ):
                return Response(
                    {"photo_ids": ["Передайте UUID всех фотографий объявления без повторов."]},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            photos_by_id = {str(photo.pk): photo for photo in photos}
            for position, photo_id in enumerate(photo_ids):
                photos_by_id[photo_id].position = position

            ListingPhoto.objects.bulk_update(photos, ["position"])

        listing = Listing.objects.prefetch_related("photos").get(pk=listing.pk)
        return Response(listing_to_dict(listing, request=request))
