import pytest
from django.urls import resolve

from apps.homepage.views import HomeView
from apps.movements.views import (
    MovementCreateView,
    MovementDetailView,
    MovementListView,
    MovementUpdateView,
)


@pytest.mark.parametrize(
    ("path", "view_class"),
    [
        ("/", HomeView),
        ("/movements/", MovementListView),
        ("/movements/1/", MovementDetailView),
        ("/movements/create/", MovementCreateView),
        ("/movements/1/edit/", MovementUpdateView),
    ],
)
def test_cbv_routes(path, view_class):
    assert resolve(path).func.view_class is view_class


def test_unknown_page_returns_404(admin_client, inventory_db):
    assert admin_client.get("/movements/", {"page": 99}).status_code == 404
