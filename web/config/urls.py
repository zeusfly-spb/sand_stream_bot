from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import path
from knox import views as knox_views

from accounts.api_views import CurrentUserView, LoginView, RegisterView
from catalog.api_views import (
    ListingCollectionView,
    ListingDetailView,
    ListingPhotoCollectionView,
    ListingPhotoDetailView,
    ListingPhotoOrderView,
    MyListingListView,
)
from config.api_views import materials_list, cities_list
from config.views import landing_page
from messaging.api_views import (
    PushDeviceRegistrationView,
    ConversationListView,
    ConversationMessagesView,
    ConversationReadView,
    ListingConversationView,
)

urlpatterns = [
    path("", landing_page, name="home"),
    path("admin/", admin.site.urls),
    path("api/accounts/register/", RegisterView.as_view(), name="api-register"),
    path("api/accounts/login/", LoginView.as_view(), name="api-login"),
    path("api/accounts/logout/", knox_views.LogoutView.as_view(), name="api-logout"),
    path("api/accounts/logout-all/", knox_views.LogoutAllView.as_view(), name="api-logout-all"),
    path("api/accounts/me/", CurrentUserView.as_view(), name="api-current-user"),
    path("api/messaging/devices/", PushDeviceRegistrationView.as_view(), name="api-push-devices"),
    path("api/messaging/conversations/", ConversationListView.as_view(), name="api-conversations"),
    path("api/messaging/listings/<uuid:listing_id>/conversation/", ListingConversationView.as_view(), name="api-listing-conversation"),
    path("api/messaging/conversations/<int:conversation_id>/messages/", ConversationMessagesView.as_view(), name="api-conversation-messages"),
    path("api/messaging/conversations/<int:conversation_id>/read/", ConversationReadView.as_view(), name="api-conversation-read"),
    path("api/catalog/listings/", ListingCollectionView.as_view(), name="api-listings"),
    path("api/catalog/my-listings/", MyListingListView.as_view(), name="api-my-listings"),
    path("api/catalog/listings/<str:pk>/", ListingDetailView.as_view(), name="api-listing-detail"),
    path("api/catalog/listings/<str:pk>/photos/", ListingPhotoCollectionView.as_view(), name="api-listing-photos"),
    path("api/catalog/listings/<str:pk>/photos/order/", ListingPhotoOrderView.as_view(), name="api-listing-photo-order"),
    path("api/catalog/listings/<str:pk>/photos/<uuid:photo_id>/", ListingPhotoDetailView.as_view(), name="api-listing-photo-detail"),
    path("api/catalog/materials/", materials_list, name="api-materials"),
    path("api/catalog/cities/", cities_list, name="api-cities"),
]

if settings.DEBUG:
    urlpatterns += static(
        settings.MEDIA_URL,
        document_root=settings.MEDIA_ROOT,
    )
