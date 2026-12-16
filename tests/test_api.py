from datetime import timedelta
from io import BytesIO

from django.contrib.auth.models import Permission, User
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from PIL import Image
import pytest
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from apps.items.models import Item, Room
from apps.movements.models import Movement

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def reset_api_throttles():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def api(admin_user):
    client = APIClient()
    client.force_authenticate(admin_user)
    return client


@pytest.mark.parametrize(
    "url",
    [
        "/api/v1/items/",
        "/api/v1/rooms/",
        "/api/v1/categories/",
        "/api/v1/conditions/",
        "/api/v1/movements/",
        "/api/v1/statistics/",
    ],
)
def test_api_requires_authentication(inventory_db, url):
    response = APIClient().get(url)
    assert response.status_code == 401
    assert response.json()["error"]["code"] == 401


def test_token_login_logout_and_permissions(inventory_db):
    user = User.objects.create_user(
        "api_reader", password="test-only-password"
    )
    user.user_permissions.add(Permission.objects.get(codename="view_item"))
    client = APIClient()
    response = client.post(
        "/api/v1/auth/token/",
        {
            "username": "api_reader",
            "password": "test-only-password",
        },
        format="json",
    )
    assert response.status_code == 200
    token = response.data["token"]
    assert "password" not in response.data
    client.credentials(HTTP_AUTHORIZATION="Token " + token)
    assert client.get("/api/v1/items/").status_code == 200
    assert client.post("/api/v1/items/", {}, format="json").status_code == 403
    assert client.get("/api/v1/movements/").status_code == 403
    assert client.delete("/api/v1/auth/logout/").status_code == 204
    assert not Token.objects.filter(key=token).exists()
    assert client.get("/api/v1/items/").status_code == 401


def test_wrong_credentials_and_login_rate(inventory_db):
    client = APIClient()
    for _ in range(5):
        response = client.post(
            "/api/v1/auth/token/",
            {
                "username": "missing",
                "password": "bad",
            },
            format="json",
        )
        assert response.status_code == 400
    assert (
        client.post("/api/v1/auth/token/", {}, format="json").status_code
        == 429
    )


def test_room_crud_and_protected_delete(api, inventory_db):
    created = api.post(
        "/api/v1/rooms/", {"name": "Тестовый склад"}, format="json"
    )
    assert created.status_code == 201
    url = f"/api/v1/rooms/{created.data['id']}/"
    assert created.data["slug"].isascii()
    assert (
        api.put(
            url,
            {"name": "Новый склад", "description": "Описание"},
            format="json",
        ).status_code
        == 200
    )
    assert (
        api.patch(url, {"description": "Изменено"}, format="json").data[
            "description"
        ]
        == "Изменено"
    )
    assert api.delete(url).status_code == 204
    assert api.get(url).status_code == 404
    assert api.delete("/api/v1/rooms/1/").status_code == 409
    assert Room.objects.filter(pk=1).exists()


def test_item_crud_generated_cost_and_readonly_fields(api, inventory_db):
    payload = {
        "name": "Ковш API",
        "category": 1,
        "condition": 1,
        "room": 1,
        "quantity": 2,
        "unit_price": 15000,
        "total_price": 1,
    }
    response = api.post("/api/v1/items/", payload, format="json")
    assert response.status_code == 201, response.data
    assert response.data["total_price"] == 30000
    pk = response.data["id"]
    url = f"/api/v1/items/{pk}/"
    updated = api.patch(url, {"quantity": 3}, format="json")
    assert updated.data["total_price"] == 45000
    assert api.patch(url, {"room": 2}, format="json").status_code == 400
    assert Item.objects.get(pk=pk).room_id == 1
    assert api.delete(url).status_code == 204
    assert api.delete("/api/v1/items/2/").status_code == 409


@pytest.mark.parametrize(
    "payload",
    [
        {"quantity": 0},
        {"unit_price": -1},
        {"category": 999},
        {"name": "   "},
        {"condition": 1},
    ],
)
def test_invalid_item_or_restore_is_rejected(api, inventory_db, payload):
    pk = 5 if "condition" in payload else 1
    before = Item.objects.get(pk=pk)
    response = api.patch(f"/api/v1/items/{pk}/", payload, format="json")
    assert response.status_code == 400
    current = Item.objects.get(pk=pk)
    assert current.quantity == before.quantity
    assert current.condition_id == before.condition_id


def test_filters_sort_pagination(api, inventory_db):
    response = api.get(
        "/api/v1/items/", {"q": "НОЖ", "room": 3, "ordering": "-unit_price"}
    )
    assert response.status_code == 200
    assert response.data["count"] == 1
    assert response.data["results"][0]["id"] == 2
    page = api.get("/api/v1/items/", {"page_size": 2})
    assert len(page.data["results"]) == 2 and "page=2" in page.data["next"]
    assert api.get("/api/v1/items/", {"q": "' OR 1=1 --"}).data["count"] == 0
    assert (
        api.get("/api/v1/items/", {"ordering": "password"}).status_code == 400
    )
    assert api.get("/api/v1/items/", {"room": "bad"}).status_code == 400
    assert api.get("/api/v1/movements/", {"date": "bad"}).status_code == 400
    assert api.get("/api/v1/items/", {"page": 999}).status_code == 404


def test_movement_lifecycle_uses_services(api, inventory_db):
    body = {
        "item": 3,
        "target": 4,
        "scheduled_for": timezone.localdate().isoformat(),
        "status": "COMPLETED",
        "source": 3,
        "note": "Проверка API",
    }
    created = api.post("/api/v1/movements/", body, format="json")
    assert created.status_code == 201, created.data
    assert created.data["status"] == "PLANNED"
    assert created.data["source"] == 1
    pk = created.data["id"]
    url = f"/api/v1/movements/{pk}/"
    assert Item.objects.get(pk=3).room_id == 1
    assert (
        api.post("/api/v1/movements/", body, format="json").status_code == 400
    )
    assert api.patch(url, {"target": 2}, format="json").status_code == 200
    assert api.get(url + "complete/").status_code == 405
    assert api.post(url + "complete/", {}, format="json").status_code == 200
    assert Item.objects.get(pk=3).room_id == 2
    assert api.patch(url, {"note": "Нельзя"}, format="json").status_code == 400
    assert api.delete(url).status_code == 405
    assert api.post(url + "cancel/", {}, format="json").status_code == 200
    assert Item.objects.get(pk=3).room_id == 1
    assert Movement.objects.get(pk=pk).status == "CANCELLED"


@pytest.mark.parametrize(
    "changes",
    [
        {"scheduled_for": "2000-01-01"},
        {"item": 4},
        {"target": 1},
    ],
)
def test_bad_movement_does_not_save(api, inventory_db, changes):
    before = Movement.objects.count()
    body = {
        "item": 3,
        "target": 4,
        "scheduled_for": timezone.localdate().isoformat(),
    }
    assert (
        api.post(
            "/api/v1/movements/", {**body, **changes}, format="json"
        ).status_code
        == 400
    )
    assert Movement.objects.count() == before


def test_future_movement_cannot_execute(api, inventory_db):
    body = {
        "item": 3,
        "target": 4,
        "scheduled_for": (
            timezone.localdate() + timedelta(days=1)
        ).isoformat(),
    }
    response = api.post("/api/v1/movements/", body, format="json")
    assert response.status_code == 201
    assert (
        api.post(
            f"/api/v1/movements/{response.data['id']}/complete/",
            {},
            format="json",
        ).status_code
        == 400
    )
    assert Item.objects.get(pk=3).room_id == 1


def test_session_auth_requires_csrf(admin_user, inventory_db):
    client = APIClient(enforce_csrf_checks=True)
    client.force_login(admin_user)
    assert (
        client.post(
            "/api/v1/rooms/", {"name": "Unsafe"}, format="json"
        ).status_code
        == 403
    )
    client.get("/items/create/")
    token = client.cookies["csrftoken"].value
    assert (
        client.post(
            "/api/v1/rooms/",
            {"name": "Safe"},
            format="json",
            HTTP_X_CSRFTOKEN=token,
        ).status_code
        == 201
    )


def test_json_errors_and_content_negotiation(api, inventory_db):
    assert (
        api.post(
            "/api/v1/rooms/", "{bad", content_type="application/json"
        ).status_code
        == 400
    )
    assert (
        api.post(
            "/api/v1/rooms/", "text", content_type="text/plain"
        ).status_code
        == 415
    )
    assert (
        api.get("/api/v1/items/", HTTP_ACCEPT="application/xml").status_code
        == 406
    )
    assert (
        api.get("/api/v1/items/", HTTP_ACCEPT="text/html").status_code == 200
    )
    assert api.get("/api/v1/items/999/").data["error"]["code"] == 404


def test_api_upload_validates_image(api, inventory_db, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    image = BytesIO()
    Image.new("RGB", (16, 16)).save(image, "PNG")
    file = SimpleUploadedFile(
        "photo.png", image.getvalue(), content_type="image/png"
    )
    response = api.patch(
        "/api/v1/items/1/", {"image": file}, format="multipart"
    )
    assert response.status_code == 200
    assert Item.objects.get(pk=1).image.storage.exists(
        Item.objects.get(pk=1).image.name
    )
    invalid = SimpleUploadedFile(
        "bad.png", b"not an image", content_type="image/png"
    )
    assert (
        api.patch(
            "/api/v1/items/1/", {"image": invalid}, format="multipart"
        ).status_code
        == 400
    )


def test_statistics_and_openapi(api, inventory_db):
    assert api.get("/api/v1/").status_code == 200
    response = api.get("/api/v1/statistics/")
    assert response.data["stats"]["total"] == 655050
    assert api.get("/api/v1/statistics/", {"min_units": -1}).status_code == 400
    client = APIClient()
    assert client.get("/api/v1/docs/").status_code == 200
    schema = client.get(
        "/api/v1/schema/", HTTP_ACCEPT="application/vnd.oai.openapi+json"
    )
    assert schema.status_code == 200
    assert "/api/v1/items/" in schema.data["paths"]
