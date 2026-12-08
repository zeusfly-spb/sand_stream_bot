from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import path
from accounts.api_views import RegisterView
from config.api_views import (
    listings_view,
    listing_detail_view,
    materials_list,
    cities_list,
    users_view,
    subscriptions_view,
)

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/accounts/register/", RegisterView.as_view(), name="api-register"),
    path("api/catalog/listings/", listings_view, name="api-listings"),
    path("api/catalog/listings/<str:pk>/", listing_detail_view, name="api-listing-detail"),
    path("api/catalog/materials/", materials_list, name="api-materials"),
    path("api/catalog/cities/", cities_list, name="api-cities"),
    path("api/accounts/users/", users_view, name="api-users"),
    path("api/catalog/subscriptions/", subscriptions_view, name="api-subscriptions"),
]

if settings.DEBUG:
    urlpatterns += static(
        settings.MEDIA_URL,
        document_root=settings.MEDIA_ROOT,
    )
