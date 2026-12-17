"""Пользователь проекта с сохранением прежней таблицы Django."""

from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils.translation import gettext_lazy as _


class User(AbstractUser):
    # Поле и имя таблицы совпадают с ранее использовавшимся auth.User.
    id = models.AutoField(
        _("ID"), primary_key=True, auto_created=True, serialize=False
    )

    class Meta(AbstractUser.Meta):
        db_table = "auth_user"
        swappable = "AUTH_USER_MODEL"
