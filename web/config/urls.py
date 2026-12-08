from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import path
from knox import views as knox_views

from accounts.api_views import CurrentUserView, LoginView, RegisterView
from catalog.api_views import (
    ListingCollectionView,
    ListingDetailView,
    MyListingListView,
)
from config.api_views import (
    materials_list,
    cities_list,
    users_view,
    subscriptions_view,
)

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/accounts/register/", RegisterView.as_view(), name="api-register"),
    path("api/accounts/login/", LoginView.as_view(), name="api-login"),
    path("api/accounts/logout/", knox_views.LogoutView.as_view(), name="api-logout"),
    path("api/accounts/logout-all/", knox_views.LogoutAllView.as_view(), name="api-logout-all"),
    path("api/accounts/me/", CurrentUserView.as_view(), name="api-current-user"),
    path("api/catalog/listings/", ListingCollectionView.as_view(), name="api-listings"),
    path("api/catalog/my-listings/", MyListingListView.as_view(), name="api-my-listings"),
    path("api/catalog/listings/<str:pk>/", ListingDetailView.as_view(), name="api-listing-detail"),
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
