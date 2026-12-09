from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from catalog.models import Listing
from catalog.serializers import ListingCreateSerializer, ListingWriteSerializer
from config.api_views import listing_to_dict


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
        serializer = ListingCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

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

        return Response(
            listing_to_dict(listing, request=request),
            status=status.HTTP_201_CREATED,
        )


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
