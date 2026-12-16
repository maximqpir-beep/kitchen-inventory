"""Сборка static без подключения секретов рабочего сервера."""

from .settings import *  # noqa: F403,F401

STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"
    },
}
