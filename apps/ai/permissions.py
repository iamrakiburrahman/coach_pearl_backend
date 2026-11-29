from rest_framework.permissions import BasePermission


class IsAdminUser(BasePermission):
    """
    Permission check to verify the authenticated user has an admin role or staff/superuser privileges.
    """
    def has_permission(self, request, view):
        return bool(
            request.user and
            request.user.is_authenticated and
            (
                getattr(request.user, 'role', None) == 'admin' or
                getattr(request.user, 'is_staff', False) or
                getattr(request.user, 'is_superuser', False)
            )
        )
