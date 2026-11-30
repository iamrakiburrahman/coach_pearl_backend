from django.db.models import Q
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError, PermissionDenied
from apps.social.models import Post, PostMedia
from apps.social.services.file_type import is_supported_file_type
from apps.groups.models import (
    GroupPost, GroupReport, GroupInvite, GroupMembership, MembershipRole,
    PrivacyLevel, GroupJoinRequest, GroupJoinRequestStatus
)

from apps.friends.services.friends import get_friends
from apps.groups.services.anonymous import get_or_create_anonymous_identity


def filter_group_search_results(queryset, search_query):
    """
    Filters the given queryset based on the search query.
    """
    if search_query:
        queryset = queryset.filter(
            Q(name__icontains=search_query) | Q(description__icontains=search_query)
        )
    return queryset


def create_group_post(user, group, caption, is_anonymous=False, media_files=None):
    """
    Create a post in a group, handling optional media files and anonymity.
    """
    # Check if the user is a member of the group
    is_member = group.memberships.filter(user=user).exists()
    is_owner = group.owner == user
    if not (is_member or is_owner):
        raise PermissionDenied("Only group members can post in this group.")

    with transaction.atomic():
        # Create core post
        post = Post.objects.create(
            user=user,
            caption=caption,
            visibility=Post.Visibility.PUBLIC
        )

        # Create media if any
        if media_files:
            for media in media_files:
                if not is_supported_file_type(media.name):
                    raise ValidationError({"error": "File not supported."})
                PostMedia.objects.create(post=post, file=media)

        # Create group post link
        is_approved = not group.post_approval  # approved automatically if group does not require approval
        # Note: Owner posts are always automatically approved
        if is_owner:
            is_approved = True

        group_post = GroupPost.objects.create(
            post=post,
            group=group,
            is_approved=is_approved,
            is_anonymous=is_anonymous
        )

        if is_anonymous:
            get_or_create_anonymous_identity(user=user, group=group)

    return group_post


def update_group_post(group_post, caption=None, is_anonymous=None):
    """
    Updates the caption of the underlying post and the anonymity of the group post.
    """
    with transaction.atomic():
        post = group_post.post
        if caption is not None:
            post.caption = caption
            post.save()
        if is_anonymous is not None:
            group_post.is_anonymous = is_anonymous
            group_post.save()
            if is_anonymous and post.user:
                get_or_create_anonymous_identity(user=post.user, group=group_post.group)
    return group_post


def delete_group_post(group_post):
    """
    Deletes the GroupPost and the underlying Post, auto-resolving any pending
    group reports tied to that post.
    """
    with transaction.atomic():
        post = group_post.post
        GroupReport.objects.filter(
            group=group_post.group,
            post=post,
            status='PENDING'
        ).update(
            status='RESOLVED',
            resolution_message='Reported post deleted by group admin.',
            resolved_at=timezone.now()
        )
        group_post.delete()
        post.delete()


def report_user_to_admin(reporter, group, reported_user=None, reason=None, details=None, post=None):
    """
    Reports a user or post in a group to the group admins.
    """
    if not reported_user and post is not None:
        reported_user = getattr(post, 'user', None)

    if not reported_user:
        raise ValidationError({"reported_user": "This field is required."})

    if reporter == reported_user:
        raise ValidationError("You cannot report yourself.")

    # Check if reporter is member/owner
    if not (group.memberships.filter(user=reporter).exists() or group.owner == reporter):
        raise PermissionDenied("You must be a member of the group to report a user.")

    # Check if reported user is member/owner
    if not (group.memberships.filter(user=reported_user).exists() or group.owner == reported_user):
        raise ValidationError("The reported user must be a member of the group.")

    return GroupReport.objects.create(
        reporter=reporter,
        group=group,
        reported_user=reported_user,
        post=post,
        reason=reason,
        details=details,
        status='PENDING'
    )


def resolve_group_report(report, admin_user, resolution_message):
    """
    Resolves a group report with a message.
    """
    group = report.group
    # Check if admin_user is owner or admin membership
    is_owner = group.owner == admin_user
    membership = group.memberships.filter(user=admin_user).first()
    is_admin = membership and membership.role in [MembershipRole.OWNER, MembershipRole.ADMIN]

    if not (is_owner or is_admin):
        raise PermissionDenied("Only group admins or owners can resolve reports.")

    report.status = 'RESOLVED'
    report.resolution_message = resolution_message
    report.resolved_at = timezone.now()
    report.save()
    return report


def get_friends_to_invite(user, group):
    """
    Get a list of friends who are not currently members of the group and don't have pending invites.
    """
    friends = get_friends(user)
    
    # Get members of the group
    member_user_ids = set(group.memberships.values_list('user_id', flat=True))
    if group.owner_id:
        member_user_ids.add(group.owner_id)

    # Get users with pending invites to this group sent by the user
    pending_invitee_ids = set(
        GroupInvite.objects.filter(
            group=group, sender=user, status='PENDING'
        ).values_list('receiver_id', flat=True)
    )

    # Filter out users who are already members or have pending invites
    friends_to_invite = [
        friend for friend in friends
        if friend.id not in member_user_ids and friend.id not in pending_invitee_ids
    ]
    return friends_to_invite


def invite_friend_to_group(sender, group, receiver):
    """
    Sends an invitation to join the group to a friend.
    """
    # Check if sender is member/owner
    if not (group.memberships.filter(user=sender).exists() or group.owner == sender):
        raise PermissionDenied("You must be a member of the group to invite friends.")

    from apps.friends.services.friends import is_blocked_bidirectional
    if is_blocked_bidirectional(sender, receiver):
        raise ValidationError("Cannot invite a blocked user.")

    # Verify receiver is a friend of sender
    friends = get_friends(sender)
    if receiver not in friends:
        raise ValidationError("You can only invite friends to the group.")

    # Verify receiver not already in group
    is_member = group.memberships.filter(user=receiver).exists()
    is_owner = group.owner == receiver
    if is_member or is_owner:
        raise ValidationError("This user is already a member of the group.")

    # Check for existing invite
    existing_invite = GroupInvite.objects.filter(
        group=group, sender=sender, receiver=receiver, status='PENDING'
    ).first()
    if existing_invite:
        return existing_invite

    return GroupInvite.objects.create(
        group=group,
        sender=sender,
        receiver=receiver,
        status='PENDING'
    )


def accept_group_invite(invite, user):
    """
    Accepts a group invite and joins the group.
    """
    if invite.receiver != user:
        raise ValidationError("This invitation was not sent to you.")
    if invite.status != 'PENDING':
        raise ValidationError("This invitation is not pending.")

    from apps.finance.services.entitlements import check_group_joining_entitlement
    check_group_joining_entitlement(user)

    with transaction.atomic():
        invite.status = 'ACCEPTED'
        invite.save()

        # Add user as a member if not already
        membership, created = GroupMembership.objects.get_or_create(
            group=invite.group,
            user=user,
            defaults={'role': MembershipRole.MEMBER}
        )
        if created:
            invite.group.member_count = GroupMembership.objects.filter(group=invite.group).count()
            invite.group.save()

    return invite


def decline_group_invite(invite, user):
    """
    Declines a group invite.
    """
    if invite.receiver != user:
        raise ValidationError("This invitation was not sent to you.")
    if invite.status != 'PENDING':
        raise ValidationError("This invitation is not pending.")

    invite.status = 'DECLINED'
    invite.save()
    return invite


def add_group_admin(owner_user, group, target_user):
    """
    Promotes a group member to ADMIN. Only the group owner can perform this action.
    """
    if group.owner != owner_user and not getattr(owner_user, 'is_staff', False):
        raise PermissionDenied("Only the group owner can add group admins.")

    if target_user == group.owner:
        raise ValidationError({"detail": "Group owner is already the group administrator."})

    membership = GroupMembership.objects.filter(group=group, user=target_user).first()
    if not membership:
        raise ValidationError({"detail": "User must be a member of the group to be made an admin."})

    if membership.role == MembershipRole.ADMIN:
        return membership

    with transaction.atomic():
        membership.role = MembershipRole.ADMIN
        membership.save(update_fields=['role'])

        try:
            from apps.main.models import Notification
            owner_name = getattr(getattr(owner_user, 'profile', None), 'full_name', None) or owner_user.email
            Notification.objects.create(
                user=target_user,
                created_by=owner_user,
                title="Group Admin Promotion",
                body=f"You have been made an admin of group '{group.name}' by {owner_name}.",
                type="GROUP_ADMIN_PROMOTED"
            )
        except Exception:
            pass

    return membership


def remove_group_admin(owner_user, group, target_user):
    """
    Demotes a group admin back to MEMBER. Only the group owner can perform this action.
    """
    if group.owner != owner_user and not getattr(owner_user, 'is_staff', False):
        raise PermissionDenied("Only the group owner can remove group admins.")

    if target_user == group.owner:
        raise ValidationError({"detail": "Cannot remove owner from admin role."})

    membership = GroupMembership.objects.filter(group=group, user=target_user).first()
    if not membership:
        raise ValidationError({"detail": "User is not a member of this group."})

    if membership.role != MembershipRole.ADMIN:
        raise ValidationError({"detail": "User is not an admin of this group."})

    with transaction.atomic():
        membership.role = MembershipRole.MEMBER
        membership.save(update_fields=['role'])

        try:
            from apps.main.models import Notification
            Notification.objects.create(
                user=target_user,
                created_by=owner_user,
                title="Group Admin Status Removed",
                body=f"You are no longer an admin of group '{group.name}'.",
                type="GROUP_ADMIN_REMOVED"
            )
        except Exception:
            pass

    return membership


def remove_group_member(actor_user, group, target_user) -> None:
    """
    Removes a member from a group.

    - Owners can remove any member or admin (except themselves).
    - Admins can remove regular members, but cannot remove the owner or other admins.
    """
    is_staff = bool(getattr(actor_user, 'is_staff', False))
    is_owner = group.owner_id == actor_user.id or is_staff
    actor_membership = group.memberships.filter(user=actor_user).first()
    is_admin = bool(
        actor_membership
        and actor_membership.role in [MembershipRole.OWNER, MembershipRole.ADMIN]
    )

    if not (is_owner or is_admin):
        raise PermissionDenied("Only group admins or owners can remove members.")

    if target_user.id == group.owner_id:
        raise ValidationError({"detail": "Group owner cannot be removed from the group."})

    if target_user.id == actor_user.id:
        raise ValidationError({"detail": "Use the leave endpoint to leave the group."})

    membership = GroupMembership.objects.filter(group=group, user=target_user).first()
    if not membership:
        raise ValidationError({"detail": "User is not a member of this group."})

    if membership.role == MembershipRole.ADMIN and not is_owner:
        raise PermissionDenied("Only the group owner can remove group admins.")

    with transaction.atomic():
        membership.delete()
        group.member_count = GroupMembership.objects.filter(group=group).count()
        group.save(update_fields=['member_count'])

        try:
            from apps.main.models import Notification
            Notification.objects.create(
                user=target_user,
                created_by=actor_user,
                title="Removed from Group",
                body=f"You have been removed from group '{group.name}'.",
                type="GROUP_MEMBER_REMOVED"
            )
        except Exception:
            pass


def get_group_admins(group):
    """
    Returns the queryset of admins for a group (including members with role ADMIN and OWNER).
    """
    return GroupMembership.objects.filter(
        group=group,
        role__in=[MembershipRole.ADMIN, MembershipRole.OWNER]
    ).select_related('user', 'user__profile').order_by('joined_at')


def handle_group_join(user, group):
    """
    Handles user attempt to join a group based on group privacy level:
    - PUBLIC: Immediately creates GroupMembership.
    - PRIVATE: Creates a pending GroupJoinRequest (or rejects if already pending) and notifies admins.
    - SECRET: Raises PermissionDenied (must be invited).
    """
    if group.owner == user or group.memberships.filter(user=user).exists():
        raise ValidationError({"detail": "You are already a member of this group."})

    from apps.finance.services.entitlements import check_group_joining_entitlement
    check_group_joining_entitlement(user)

    if group.privacy == PrivacyLevel.PUBLIC:
        with transaction.atomic():
            membership = GroupMembership.objects.create(
                group=group,
                user=user,
                role=MembershipRole.MEMBER
            )
            group.member_count = GroupMembership.objects.filter(group=group).count()
            group.save(update_fields=['member_count'])

        return {
            "status": "JOINED",
            "membership": membership,
            "detail": "Successfully joined the group."
        }

    elif group.privacy == PrivacyLevel.PRIVATE:
        if GroupJoinRequest.objects.filter(group=group, user=user, status=GroupJoinRequestStatus.PENDING).exists():
            raise ValidationError({"detail": "A join request is already pending for this group."})

        with transaction.atomic():
            join_request = GroupJoinRequest.objects.create(
                group=group,
                user=user,
                status=GroupJoinRequestStatus.PENDING
            )

            # Notify group admins & owner
            try:
                from apps.main.models import Notification
                admin_users = set()
                if group.owner:
                    admin_users.add(group.owner)
                for admin_membership in GroupMembership.objects.filter(
                    group=group,
                    role__in=[MembershipRole.ADMIN, MembershipRole.OWNER]
                ).select_related('user'):
                    admin_users.add(admin_membership.user)

                user_name = getattr(getattr(user, 'profile', None), 'full_name', None) or user.email
                for admin_user in admin_users:
                    if admin_user != user:
                        Notification.objects.create(
                            user=admin_user,
                            created_by=user,
                            title="New Group Join Request",
                            body=f"{user_name} requested to join '{group.name}'.",
                            type="GROUP_JOIN_REQUESTED"
                        )
            except Exception:
                pass

        return {
            "status": "PENDING",
            "join_request": join_request,
            "detail": "Join request submitted. Awaiting approval from group admin."
        }

    elif group.privacy == PrivacyLevel.SECRET:
        raise PermissionDenied("Secret groups can only be joined via direct invitation.")

    else:
        raise ValidationError({"detail": f"Unsupported group privacy level: {group.privacy}"})


def get_group_join_requests(admin_user, group, status_filter=None):
    """
    Returns queryset of join requests for a group. Only owner or admins can access.
    """
    is_owner = group.owner == admin_user or getattr(admin_user, 'is_staff', False)
    is_admin = group.memberships.filter(user=admin_user, role__in=[MembershipRole.OWNER, MembershipRole.ADMIN]).exists()
    if not (is_owner or is_admin):
        raise PermissionDenied("Only group admins or owners can view join requests.")

    queryset = GroupJoinRequest.objects.filter(group=group).select_related('user', 'user__profile', 'responded_by', 'responded_by__profile')
    if status_filter:
        queryset = queryset.filter(status=status_filter.upper())

    return queryset.order_by('-created_at')


def accept_group_join_request(admin_user, join_request):
    """
    Approves a pending join request, creating group membership and notifying user.
    """
    group = join_request.group
    is_owner = group.owner == admin_user or getattr(admin_user, 'is_staff', False)
    is_admin = group.memberships.filter(user=admin_user, role__in=[MembershipRole.OWNER, MembershipRole.ADMIN]).exists()
    if not (is_owner or is_admin):
        raise PermissionDenied("Only group admins or owners can accept join requests.")

    if join_request.status != GroupJoinRequestStatus.PENDING:
        raise ValidationError({"detail": "Only pending join requests can be accepted."})

    from apps.finance.services.entitlements import check_group_joining_entitlement
    check_group_joining_entitlement(join_request.user)

    with transaction.atomic():
        join_request.status = GroupJoinRequestStatus.ACCEPTED
        join_request.responded_at = timezone.now()
        join_request.responded_by = admin_user
        join_request.save(update_fields=['status', 'responded_at', 'responded_by'])

        membership, created = GroupMembership.objects.get_or_create(
            group=group,
            user=join_request.user,
            defaults={'role': MembershipRole.MEMBER}
        )
        if created:
            group.member_count = GroupMembership.objects.filter(group=group).count()
            group.save(update_fields=['member_count'])

        try:
            from apps.main.models import Notification
            Notification.objects.create(
                user=join_request.user,
                created_by=admin_user,
                title="Group Join Request Accepted",
                body=f"Your request to join '{group.name}' has been accepted.",
                type="GROUP_JOIN_ACCEPTED"
            )
        except Exception:
            pass

    return join_request


def decline_group_join_request(admin_user, join_request):
    """
    Declines a pending join request and notifies the requesting user.
    """
    group = join_request.group
    is_owner = group.owner == admin_user or getattr(admin_user, 'is_staff', False)
    is_admin = group.memberships.filter(user=admin_user, role__in=[MembershipRole.OWNER, MembershipRole.ADMIN]).exists()
    if not (is_owner or is_admin):
        raise PermissionDenied("Only group admins or owners can decline join requests.")

    if join_request.status != GroupJoinRequestStatus.PENDING:
        raise ValidationError({"detail": "Only pending join requests can be declined."})

    with transaction.atomic():
        join_request.status = GroupJoinRequestStatus.DECLINED
        join_request.responded_at = timezone.now()
        join_request.responded_by = admin_user
        join_request.save(update_fields=['status', 'responded_at', 'responded_by'])

        try:
            from apps.main.models import Notification
            Notification.objects.create(
                user=join_request.user,
                created_by=admin_user,
                title="Group Join Request Declined",
                body=f"Your request to join '{group.name}' has been declined.",
                type="GROUP_JOIN_DECLINED"
            )
        except Exception:
            pass

    return join_request


