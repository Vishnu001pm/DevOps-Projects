from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

# The backend only serves the JSON API and the Django admin. The web page itself lives in
# ../frontend and is served separately; a reverse proxy sends "/" to the frontend and
# "/api/" + "/admin/" to this service.
urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("restaurant.urls")),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
