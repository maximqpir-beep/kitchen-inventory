"""Инициализация нового стенда; существующие записи не заменяются."""

from django.core.management import call_command
from django.core.management.base import BaseCommand
from apps.items.models import Category, Condition, Item, Room
from apps.movements.models import Movement


class Command(BaseCommand):
    def handle(self, *args, **options):
        if any(
            model.objects.exists()
            for model in (Category, Condition, Room, Item, Movement)
        ):
            self.stdout.write("Данные уже есть — импорт пропущен.")
        else:
            call_command("import_legacy")
