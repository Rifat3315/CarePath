from django.urls import path

from . import views

app_name = "recommender"

urlpatterns = [path("", views.for_you, name="for_you")]
