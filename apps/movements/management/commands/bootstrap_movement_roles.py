"""Первичная настройка роли менеджера журнала."""

from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand
from django.db import transaction


class Command(BaseCommand):
    help = "Создать группу «Менеджеры перемещений» и назначить права."

    @transaction.atomic
    def handle(self, *args, **options):
        group, _ = Group.objects.get_or_create(name="Менеджеры перемещений")
        group.permissions.add(*Permission.objects.filter(
            content_type__app_label="movements",
            content_type__model="movement",
            codename__in=[
                "view_movement", "add_movement", "change_movement",
                "manage_all_movements",
            ],
        ))
        self.stdout.write(self.style.SUCCESS(
            f"{group.name}: права настроены."
        ))
