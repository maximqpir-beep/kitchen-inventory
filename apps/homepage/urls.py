from django.urls import path

from . import views

app_name = "homepage"
urlpatterns = [
    path("", views.HomeView.as_view(), name="index"),
    path("statistics/", views.statistics, name="statistics"),
    path("rooms/<slug:slug>/", views.room_detail, name="room_detail"),
    path("rooms/", views.rooms_list, name="rooms"),
]
