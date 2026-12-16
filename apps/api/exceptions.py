"""Единый JSON для ошибок; подробности инфраструктуры остаются в логах."""

import logging
from django.core.exceptions import ValidationError as ModelValidationError
from django.db import IntegrityError, OperationalError, ProgrammingError
from django.db.models import ProtectedError
from rest_framework import exceptions, status
from rest_framework.response import Response
from rest_framework.views import exception_handler as default_handler

logger = logging.getLogger(__name__)


def exception_handler(exc, context):
    if isinstance(exc, ModelValidationError):
        details = (
            exc.message_dict if hasattr(exc, "message_dict") else exc.messages
        )
        exc = exceptions.ValidationError(details)
    if isinstance(exc, ProtectedError):
        response = Response(
            {"detail": "Запись используется другими объектами."},
            status=status.HTTP_409_CONFLICT,
        )
    elif isinstance(exc, IntegrityError):
        response = Response(
            {"detail": "Данные конфликтуют с существующей записью."},
            status=status.HTTP_409_CONFLICT,
        )
    elif isinstance(exc, (OperationalError, ProgrammingError)):
        logger.exception("API storage error")
        response = Response(
            {"detail": "Хранилище временно недоступно."}, status=503
        )
    else:
        response = default_handler(exc, context)
    if response is None:
        logger.exception("Unhandled API error")
        response = Response(
            {"detail": "Внутренняя ошибка сервера."}, status=500
        )
    if response is not None:
        response.data = {
            "error": {"code": response.status_code, "details": response.data}
        }
    return response
