"""Ограничение журнала владельцем; менеджер видит все записи."""
from .models import Movement


MANAGE_ALL = "movements.manage_all_movements"


def can_manage_movements(user):
    return user.is_authenticated and user.has_perm(MANAGE_ALL)


def visible_movements(user, queryset=None):
    if queryset is None:
        queryset = Movement.objects.all()
    if not user.is_authenticated:
        return queryset.none()
    if can_manage_movements(user):
        return queryset
    return queryset.filter(owner=user)
