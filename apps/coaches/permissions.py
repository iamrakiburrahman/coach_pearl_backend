from rest_framework import permissions
from apps.coaches.models import CoachProfile


class IsCoach(permissions.BasePermission):
    """
    Permission class that only allows access to authenticated users with the 'coach' role.
    """
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.role == 'coach')


class IsVerifiedCoach(permissions.BasePermission):
    """
    Permission class that only allows access to authenticated coaches who are verified,
    approved, and have an active user account.
    """
    message = "Only verified and approved coaches have access to this action."

    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated and request.user.role == 'coach'):
            return False
        if not request.user.is_active:
            return False
        coach_profile = getattr(request.user, 'coach_profile', None)
        return bool(
            coach_profile and 
            coach_profile.verified and 
            coach_profile.status == CoachProfile.CoachStatus.APPROVED
        )


class IsUser(permissions.BasePermission):
    """
    Permission class that only allows access to authenticated users with the 'user' role.
    """
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.role == 'user')
