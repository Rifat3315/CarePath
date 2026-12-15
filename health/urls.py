from django.urls import path

from . import views

app_name = "health"

urlpatterns = [
    path("", views.checker, name="checker"),
    path("result/<int:pk>/", views.result, name="result"),
]
