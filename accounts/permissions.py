from rest_framework.permissions import BasePermission


class RBACPermission(BasePermission):
    """
    Simple role-based permission: role.permissions is a dict of scope -> actions.
    Example: {"sales.customers": ["view", "create", "update", "delete"]}.
    """

    action_map = {
        "GET": "view",
        "OPTIONS": "view",
        "HEAD": "view",
        "POST": "create",
        "PUT": "update",
        "PATCH": "update",
        "DELETE": "delete",
    }

    def has_permission(self, request, view):
        scope = getattr(view, "rbac_scope", None)
        if not scope:
            return request.user and request.user.is_authenticated
        if not request.user or not request.user.is_authenticated:
            return False
        if request.user.is_superuser:
            return True
        role = getattr(request.user, "role", None)
        if not role:
            return False
        permissions = role.permissions or {}
        allowed_actions = permissions.get(scope, [])
        if isinstance(allowed_actions, str):
            allowed_actions = [allowed_actions]
        action = self.action_map.get(request.method, "view")
        return "*" in allowed_actions or action in allowed_actions
