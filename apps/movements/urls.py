from django.urls import path

from . import views

app_name = "movements"
urlpatterns = [
    path("create/", views.MovementCreateView.as_view(), name="create"),
    path(
        "<int:movement_id>/edit/",
        views.MovementUpdateView.as_view(),
        name="edit",
    ),
    path("<int:movement_id>/cancel/", views.cancel, name="cancel"),
    path("<int:movement_id>/complete/", views.complete, name="complete"),
    path("", views.MovementListView.as_view(), name="list"),
    path(
        "<int:movement_id>/",
        views.MovementDetailView.as_view(),
        name="detail",
    ),
]
