"""Права, которые нужны при построении навигации."""


def account_access(request):
    return {
        "can_manage_movements": request.user.has_perm(
            "movements.manage_all_movements"
        ),
    }
