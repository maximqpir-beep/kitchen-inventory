"""Одноразовый этап обновления старой базы перед обычным migrate."""

from .settings import *  # noqa: F401,F403

AUTH_USER_MODEL = "auth.User"
