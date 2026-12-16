from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.routers import APIRootView, DefaultRouter
from rest_framework.permissions import IsAuthenticated
from . import views

app_name = "api"


class AuthenticatedRoot(APIRootView):
    permission_classes = [IsAuthenticated]


router = DefaultRouter()
router.APIRootView = AuthenticatedRoot
router.register("items", views.ItemViewSet)
router.register("rooms", views.RoomViewSet)
router.register("categories", views.CategoryViewSet)
router.register("conditions", views.ConditionViewSet)
router.register("movements", views.MovementViewSet)
urlpatterns = [
    path("auth/token/", views.TokenLogin.as_view(), name="token"),
    path("auth/logout/", views.TokenLogout.as_view(), name="logout"),
    path("session/", include("rest_framework.urls")),
    path("schema/", SpectacularAPIView.as_view(), name="schema"),
    path(
        "docs/",
        SpectacularSwaggerView.as_view(url_name="api:schema"),
        name="docs",
    ),
    path("statistics/", views.StatisticsView.as_view(), name="statistics"),
    path("", include(router.urls)),
]
