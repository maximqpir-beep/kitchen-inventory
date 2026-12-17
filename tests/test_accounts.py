"""Проверки пользовательских сценариев ПР14."""

import re
from email import policy
from email.parser import BytesParser
from urllib.parse import urlsplit

from django.contrib.auth import get_user_model
from django.test import Client
from django.urls import reverse
import pytest


pytestmark = pytest.mark.django_db

PASSWORD = "T8*3qJv!9mK2fNx4"
NEW_PASSWORD = "N1#6zK8*7ThS4rJ2"


@pytest.fixture
def member():
    return get_user_model().objects.create_user(
        "anna", email="anna@example.test", password=PASSWORD
    )


def test_registration_and_confirmation(client):
    response = client.post(
        reverse("accounts:signup"),
        {
            "username": "ignat",
            "email": "Ignat@Example.TEST",
            "password1": PASSWORD,
            "password2": PASSWORD,
        },
        follow=True,
    )
    assert response.redirect_chain == [
        (reverse("accounts:signup_done"), 302)
    ], response.context.get("form")
    assert "Аккаунт создан" in response.content.decode()
    user = get_user_model().objects.get(username="ignat")
    assert user.email == "ignat@example.test"
    assert user.check_password(PASSWORD)
    assert not user.is_staff and not user.is_superuser


def test_registration_rejects_reserved_login_and_duplicate_email(
    client, member
):
    response = client.post(
        reverse("accounts:signup"),
        {
            "username": "admin",
            "email": "Anna@Example.Test",
            "password1": "12345678",
            "password2": "12345678",
        },
    )
    assert response.status_code == 200
    assert {"username", "email", "password2"} <= set(
        response.context["form"].errors
    )
    assert get_user_model().objects.count() == 1


def test_login_logout_and_profile(client, member):
    profile = reverse("accounts:profile")
    login = reverse("accounts:login")
    assert client.get(profile).url == f"{login}?next={profile}"
    response = client.post(
        login, {"username": member.username, "password": PASSWORD}, follow=True
    )
    assert response.redirect_chain == [(profile, 302)]
    assert member.email in response.content.decode()
    logout = reverse("accounts:logout")
    assert client.get(logout).status_code == 405
    assert client.get(profile).status_code == 200
    assert client.post(logout).status_code == 302
    assert client.get(profile).status_code == 302


def test_profile_edit_changes_current_user_only(client, member):
    other = get_user_model().objects.create_user("other")
    client.force_login(member)
    response = client.post(
        reverse("accounts:profile_edit"),
        {
            "first_name": "Анна",
            "last_name": "Орлова",
            "email": "new-anna@example.test",
        },
    )
    assert response.url == reverse("accounts:profile")
    member.refresh_from_db()
    other.refresh_from_db()
    assert member.get_full_name() == "Анна Орлова"
    assert member.email == "new-anna@example.test"
    assert other.first_name == "" and other.email == ""


def test_password_change_keeps_current_session(client, member):
    client.force_login(member)
    response = client.post(
        reverse("accounts:password_change"),
        {
            "old_password": PASSWORD,
            "new_password1": NEW_PASSWORD,
            "new_password2": NEW_PASSWORD,
        },
    )
    assert response.url == reverse("accounts:password_change_done")
    member.refresh_from_db()
    assert member.check_password(NEW_PASSWORD)
    assert client.get(reverse("accounts:profile")).status_code == 200


def test_file_based_reset_and_one_time_link(
    client, member, settings, tmp_path
):
    settings.EMAIL_BACKEND = (
        "django.core.mail.backends.filebased.EmailBackend"
    )
    settings.EMAIL_FILE_PATH = tmp_path
    response = client.post(
        reverse("accounts:password_reset"), {"email": member.email}
    )
    assert response.url == reverse("accounts:password_reset_done")
    files = list(tmp_path.iterdir())
    assert len(files) == 1
    message = BytesParser(policy=policy.default).parsebytes(
        files[0].read_bytes()
    )
    assert message["To"] == member.email
    body = message.get_content()
    url = re.search(r"https?://[^\s]+", body).group()
    token_path = urlsplit(url).path
    response = client.get(token_path, follow=True)
    assert response.status_code == 200
    redirect = response.redirect_chain[-1][0]
    response = client.post(
        redirect,
        {"new_password1": NEW_PASSWORD, "new_password2": NEW_PASSWORD},
    )
    assert response.url == reverse("accounts:password_reset_complete")
    member.refresh_from_db()
    assert member.check_password(NEW_PASSWORD)
    response = client.get(token_path)
    assert not response.context["validlink"]


def test_unknown_email_does_not_create_file(client, settings, tmp_path):
    settings.EMAIL_BACKEND = (
        "django.core.mail.backends.filebased.EmailBackend"
    )
    settings.EMAIL_FILE_PATH = tmp_path
    response = client.post(
        reverse("accounts:password_reset"),
        {"email": "missing@example.test"},
    )
    assert response.url == reverse("accounts:password_reset_done")
    assert not list(tmp_path.iterdir())


def test_auth_form_requires_csrf():
    client = Client(enforce_csrf_checks=True)
    response = client.post(reverse("accounts:signup"), {})
    assert response.status_code == 403
    assert "Не удалось проверить запрос" in response.content.decode()


def test_admin_supports_configured_user_model(admin_client, member):
    for name in ("accounts_user_changelist", "accounts_user_add"):
        response = admin_client.get(reverse(f"admin:{name}"))
        assert response.status_code == 200
    response = admin_client.get(
        reverse("admin:accounts_user_change", args=[member.pk])
    )
    assert response.status_code == 200
