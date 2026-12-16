from rest_framework.permissions import BasePermission, DjangoModelPermissions


class ModelPermissions(DjangoModelPermissions):
    """Включая view-права: одного факта входа недостаточно."""

    perms_map = {
        **DjangoModelPermissions.perms_map,
        "GET": ["%(app_label)s.view_%(model_name)s"],
        "HEAD": ["%(app_label)s.view_%(model_name)s"],
        "OPTIONS": ["%(app_label)s.view_%(model_name)s"],
    }

    def has_permission(self, request, view):
        if getattr(view, "action", "") in ("cancel", "complete"):
            return request.user.has_perm("movements.change_movement")
        return super().has_permission(request, view)


class CanViewStatistics(BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.has_perms(
            [
                "items.view_item",
                "movements.view_movement",
            ]
        )
