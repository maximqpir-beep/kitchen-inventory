from django.db.models import Q
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import mixins, serializers, viewsets
from rest_framework.authtoken.views import ObtainAuthToken
from rest_framework.authentication import TokenAuthentication
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.items.models import Category, Condition, Item, Room
from apps.movements.models import Movement
from apps.movements.services import cancel_movement, complete_movement
from config import orm
from .permissions import CanViewStatistics
from .serializers import (
    CategorySerializer,
    ConditionSerializer,
    ItemFilters,
    ItemSerializer,
    MovementFilters,
    MovementSerializer,
    RoomSerializer,
    StatisticsSerializer,
)


class TokenLogin(ObtainAuthToken):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "token_login"


class TokenLogout(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    @extend_schema(request=None, responses={204: None})
    def delete(self, request):
        if request.auth is not None:
            request.auth.delete()
        return Response(status=204)


class CategoryViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer


class ConditionViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Condition.objects.all()
    serializer_class = ConditionSerializer


class RoomViewSet(viewsets.ModelViewSet):
    queryset = Room.objects.all()
    serializer_class = RoomSerializer


@extend_schema_view(list=extend_schema(parameters=[ItemFilters]))
class ItemViewSet(viewsets.ModelViewSet):
    queryset = Item.objects.with_related()
    serializer_class = ItemSerializer

    def get_queryset(self):
        query = self.queryset.all()
        if self.action != "list":
            return query
        filters = ItemFilters(data=self.request.query_params)
        filters.is_valid(raise_exception=True)
        data = filters.validated_data
        if data.get("q"):
            term = data["q"].casefold()
            query = query.filter(
                Q(name_search__contains=term)
                | Q(category__name_search__contains=term)
            )
        for field in ("room", "category", "condition"):
            if field in data:
                query = query.filter(**{field + "_id": data[field]})
        order = data.get("ordering", "name")
        order = {"name": "name_search", "-name": "-name_search"}.get(
            order, order
        )
        return query.order_by(order, "pk")


@extend_schema_view(list=extend_schema(parameters=[MovementFilters]))
class MovementViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    queryset = Movement.objects.with_related()
    serializer_class = MovementSerializer

    def get_queryset(self):
        query = self.queryset.all()
        if self.action != "list":
            return query
        filters = MovementFilters(data=self.request.query_params)
        filters.is_valid(raise_exception=True)
        data = filters.validated_data
        if "date" in data:
            query = query.for_date(data["date"])
        if "status" in data:
            query = query.filter(status=data["status"])
        if "item" in data:
            query = query.filter(item_id=data["item"])
        if "room" in data:
            query = query.filter(
                Q(source_id=data["room"]) | Q(target_id=data["room"])
            )
        return query.order_by(data.get("ordering", "-scheduled_for"), "-pk")

    @extend_schema(request=None, responses=MovementSerializer)
    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        move = self.get_object()
        return Response(self.get_serializer(cancel_movement(move.pk)).data)

    @extend_schema(request=None, responses=MovementSerializer)
    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        move = self.get_object()
        return Response(self.get_serializer(complete_movement(move.pk)).data)


class StatisticsView(APIView):
    permission_classes = [CanViewStatistics]

    @extend_schema(responses=StatisticsSerializer)
    def get(self, request):
        class Filters(serializers.Serializer):
            min_units = serializers.IntegerField(
                default=2, min_value=0, max_value=1000000
            )

        filters = Filters(data=request.query_params)
        filters.is_valid(raise_exception=True)
        data = orm.statistics(filters.validated_data["min_units"])
        return Response(StatisticsSerializer(data).data)
