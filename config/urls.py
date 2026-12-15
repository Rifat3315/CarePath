from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

admin.site.site_header = "CarePath Admin"
admin.site.site_title = "CarePath Admin"
admin.site.index_title = "Manage the portal"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("i18n/", include("django.conf.urls.i18n")),  # POST /i18n/setlang/ switches the language
    path("", include("core.urls")),
    path("accounts/", include("accounts.urls")),
    path("symptom-checker/", include("health.urls")),
    path("shop/", include("catalog.urls")),
    path("orders/", include("orders.urls")),
    path("hospitals/", include("hospitals.urls")),
    path("recommendations/", include("recommender.urls")),
    path("assistant/", include("chatbot.urls")),
    path("dashboard/", include("dashboard.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

handler404 = "core.views.not_found"
