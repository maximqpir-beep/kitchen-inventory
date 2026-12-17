from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.core.management import call_command
from django.test import Client
from django.utils import timezone
import pytest

from apps.items.models import Item
from apps.movements.models import Movement
from apps.movements.permissions import MANAGE_ALL


@pytest.fixture
def users(db):
    model = get_user_model()
    return tuple(
        model.objects.create_user(name, email=f"{name}@example.test")
        for name in ("planner", "colleague")
    )


def plan(item, target, owner=None, day=None):
    return Movement.objects.create(
        item=item,
        source=item.room,
        target_id=target,
        scheduled_for=day or timezone.localdate(),
        owner=owner,
    )


def test_owner_assigned_by_view_and_can_edit_and_cancel(
    client, inventory_db, users
):
    current, other = users
    assert client.get("/movements/").status_code == 302
    assert client.get("/movements/create/").status_code == 302
    client.force_login(current)
    data = {
        "item": 3,
        "target": 2,
        "scheduled_for": timezone.localdate(),
        "note": "Свой план",
        "owner": other.pk,
    }
    assert client.post("/movements/create/", data).status_code == 302
    move = Movement.objects.get(note="Свой план")
    assert move.owner_id == current.pk
    assert client.get(move.get_absolute_url()).status_code == 200
    assert client.post(
        f"/movements/{move.pk}/edit/", {**data, "note": "Уточнение"}
    ).status_code == 302
    move.refresh_from_db()
    assert move.note == "Уточнение"
    assert move.owner_id == current.pk
    assert client.get(f"/movements/{move.pk}/cancel/").status_code == 405
    assert client.post(f"/movements/{move.pk}/complete/").status_code == 403
    assert client.post(f"/movements/{move.pk}/cancel/").status_code == 302
    move.refresh_from_db()
    assert move.status == Movement.Status.CANCELLED


def test_private_scope_survives_filters_and_pagination(
    client, inventory_db, users
):
    current, other = users
    item = Item.objects.get(pk=3)
    start = timezone.localdate()
    own = {
        plan(item, 2, current, start + timedelta(days=n)).pk
        for n in range(22)
    }
    foreign = plan(item, 2, other, start + timedelta(days=30))
    client.force_login(current)
    params = {
        "status": "PLANNED", "item": item.pk, "room": 2,
        "sort": "oldest",
    }
    first = client.get("/movements/", params)
    assert first.context["paginator"].count == 22
    assert "page=2" in first.content.decode()
    assert "sort=oldest" in first.content.decode()
    second = client.get("/movements/", {**params, "page": 2})
    assert len(second.context["movements"]) == 2
    assert {obj.pk for obj in second.context["movements"]} <= own
    assert client.get(foreign.get_absolute_url()).status_code == 404
    assert client.get(f"/movements/{foreign.pk}/edit/").status_code == 404
    assert client.post(f"/movements/{foreign.pk}/cancel/").status_code == 404
    assert client.post("/movements/99999/cancel/").status_code == 404
    foreign.refresh_from_db()
    assert foreign.status == Movement.Status.PLANNED


def test_manager_and_individual_grant(client, inventory_db, users):
    current, other = users
    move = plan(Item.objects.get(pk=3), 2, other)
    client.force_login(current)
    assert client.get(move.get_absolute_url()).status_code == 404
    call_command("bootstrap_movement_roles")
    call_command("bootstrap_movement_roles")
    group = Group.objects.get(name="Менеджеры перемещений")
    permission = Permission.objects.get(
        content_type__app_label="movements",
        codename=MANAGE_ALL.split(".")[1],
    )
    assert group.permissions.count() == 4
    current.groups.add(group)
    assert client.get(move.get_absolute_url()).status_code == 200
    current.groups.remove(group)
    assert client.get(move.get_absolute_url()).status_code == 404
    current.user_permissions.add(permission)
    assert client.get(move.get_absolute_url()).status_code == 200
    current.user_permissions.remove(permission)
    assert client.get(move.get_absolute_url()).status_code == 404


def test_owner_cancel_requires_csrf(inventory_db, users):
    current, _ = users
    move = plan(Item.objects.get(pk=3), 2, current)
    client = Client(enforce_csrf_checks=True)
    client.force_login(current)
    assert client.post(f"/movements/{move.pk}/cancel/").status_code == 403
    move.refresh_from_db()
    assert move.status == Movement.Status.PLANNED
