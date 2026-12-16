from django.db import transaction
from rest_framework import serializers

from apps.items.forms import ItemForm
from apps.items.models import Category, Condition, Item, Room
from apps.movements.models import Movement
from apps.movements.services import save_plan


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ("id", "name")


class ConditionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Condition
        fields = ("id", "name", "usable")


class RoomSerializer(serializers.ModelSerializer):
    class Meta:
        model = Room
        fields = ("id", "name", "description", "slug")
        read_only_fields = ("id", "slug")


class ItemSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(
        source="category.name", read_only=True
    )
    condition_name = serializers.CharField(
        source="condition.name", read_only=True
    )
    room_name = serializers.CharField(source="room.name", read_only=True)

    class Meta:
        model = Item
        fields = (
            "id",
            "name",
            "category",
            "category_name",
            "condition",
            "condition_name",
            "room",
            "room_name",
            "quantity",
            "unit_price",
            "total_price",
            "image",
        )
        read_only_fields = ("id", "total_price")

    def validate_room(self, value):
        if self.instance and value.pk != self.instance.room_id:
            raise serializers.ValidationError(
                "Смена помещения — через перемещение."
            )
        return value

    def validate_image(self, value):
        # Используется та же проверка изображений, что в HTML-форме.
        form = ItemForm()
        form.cleaned_data = {"image": value}
        return form.clean_image()

    @transaction.atomic
    def create(self, validated_data):
        obj = Item(**validated_data)
        obj.name_search = obj.name.strip().casefold()
        obj.full_clean()
        obj.save()
        obj.refresh_from_db()
        return obj

    @transaction.atomic
    def update(self, instance, validated_data):
        for field, value in validated_data.items():
            setattr(instance, field, value)
        instance.name_search = instance.name.strip().casefold()
        instance.full_clean()
        instance.save()
        instance.refresh_from_db()
        return instance


class MovementSerializer(serializers.ModelSerializer):
    item_name = serializers.CharField(source="item.name", read_only=True)
    source_name = serializers.CharField(source="source.name", read_only=True)
    target_name = serializers.CharField(source="target.name", read_only=True)
    status_display = serializers.CharField(
        source="get_status_display", read_only=True
    )

    class Meta:
        model = Movement
        fields = (
            "id",
            "item",
            "item_name",
            "source",
            "source_name",
            "target",
            "target_name",
            "scheduled_for",
            "status",
            "status_display",
            "note",
            "created_at",
            "executed_at",
        )
        read_only_fields = (
            "id",
            "source",
            "status",
            "created_at",
            "executed_at",
        )
        # Уникальность активного плана проверяет общий сервис с учетом статуса.
        validators = []

    def create(self, validated_data):
        return save_plan(Movement(**validated_data))

    def update(self, instance, validated_data):
        for field, value in validated_data.items():
            setattr(instance, field, value)
        return save_plan(instance)


class ItemFilters(serializers.Serializer):
    q = serializers.CharField(required=False, max_length=200)
    room = serializers.IntegerField(required=False, min_value=1)
    category = serializers.IntegerField(required=False, min_value=1)
    condition = serializers.IntegerField(required=False, min_value=1)
    ordering = serializers.ChoiceField(
        required=False,
        choices=[
            "name",
            "-name",
            "quantity",
            "-quantity",
            "unit_price",
            "-unit_price",
            "total_price",
            "-total_price",
        ],
    )


class MovementFilters(serializers.Serializer):
    date = serializers.DateField(required=False)
    status = serializers.ChoiceField(
        required=False, choices=Movement.Status.values
    )
    item = serializers.IntegerField(required=False, min_value=1)
    room = serializers.IntegerField(required=False, min_value=1)
    ordering = serializers.ChoiceField(
        required=False,
        choices=[
            "scheduled_for",
            "-scheduled_for",
            "created_at",
            "-created_at",
        ],
    )


class StatisticsSerializer(serializers.Serializer):
    stats = serializers.DictField()
    moves = serializers.DictField()
    prices = serializers.DictField()
    categories = serializers.ListField(child=serializers.DictField())
    rooms = serializers.ListField(child=serializers.DictField())
    conditions = serializers.ListField(child=serializers.DictField())
    heavy_rooms = serializers.ListField(child=serializers.DictField())
