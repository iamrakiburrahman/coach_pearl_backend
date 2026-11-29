from rest_framework.permissions import BasePermission

class IsGroupOwner(BasePermission):
    """
    Custom permission to only allow owners of a group to edit it.
    """

    def has_object_permission(self, request, view, obj):
        # Check if the user is the owner of the group
        return obj.owner == request.user

class IsGroupAdminOrOwner(BasePermission):
    """
    Custom permission to only allow admins or owners of a group to edit it.
    """

    def has_object_permission(self, request, view, obj):
        # Check if the user is the owner or an admin of the group
        if obj.owner == request.user:
            return True
        membership = obj.memberships.filter(user=request.user).first()
        return membership and membership.role in ['OWNER', 'ADMIN']

class IsGroupMember(BasePermission):
    """
    Custom permission to only allow members of a group to view it.
    """

    def has_object_permission(self, request, view, obj):
        # Check if the user is a member of the group
        return obj.memberships.filter(user=request.user).exists()

class IsGroupParticipant(BasePermission):
    """
    Custom permission to only allow participants (members, admins, or owners) of a group to view it.
    """

    def has_object_permission(self, request, view, obj):
        # Check if the user is a participant of the group
        return obj.memberships.filter(user=request.user).exists() or obj.owner == request.user
