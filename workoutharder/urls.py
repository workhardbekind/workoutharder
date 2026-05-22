from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

from challenges.views import home
from activities.urls import api_urlpatterns as activities_api_urls

urlpatterns = [
    path("", home, name="home"),
    path("admin/", admin.site.urls),
    path("accounts/", include("accounts.urls")),
    path("families/", include("families.urls")),
    path("challenges/", include("challenges.urls")),
    path("activities/", include("activities.urls")),
    path("messages/", include("dm.urls")),
] + activities_api_urls

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
