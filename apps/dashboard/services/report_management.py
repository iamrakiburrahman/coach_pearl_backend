from typing import Optional
from django.db.models import Q
from rest_framework.exceptions import ValidationError
from apps.main.models import Report

def get_reports_list_data(search_query: Optional[str] = None, status_filter: Optional[str] = None, target_source_filter: Optional[str] = None):
    """
    Returns a queryset of user reports ordered by created_at desc.
    Supports filtering by status ('pending', 'resolved', or 'all'), target_source, and searching by reason, details, target_source, target_id, reporter/reported user email/full_name.
    """
    queryset = Report.objects.select_related(
        'reporter',
        'reported_user',
        'reporter__profile',
        'reported_user__profile',
        'reporter__coach_profile',
        'reported_user__coach_profile'
    ).order_by('-created_at')

    # Apply status filter
    if status_filter:
        status_filter_lower = status_filter.lower()
        if status_filter_lower in ['pending', 'resolved']:
            queryset = queryset.filter(status__iexact=status_filter_lower)
        elif status_filter_lower != 'all':
            raise ValidationError({"status": "Invalid status filter. Must be one of ['pending', 'resolved', 'all']."})

    # Apply target source filter
    if target_source_filter:
        queryset = queryset.filter(target_source__iexact=target_source_filter)

    # Apply search filter
    if search_query:
        queryset = queryset.filter(
            Q(reason__icontains=search_query) |
            Q(details__icontains=search_query) |
            Q(target_source__icontains=search_query) |
            Q(target_id__icontains=search_query) |
            Q(reporter__email__icontains=search_query) |
            Q(reporter__profile__full_name__icontains=search_query) |
            Q(reporter__coach_profile__name__icontains=search_query) |
            Q(reported_user__email__icontains=search_query) |
            Q(reported_user__profile__full_name__icontains=search_query) |
            Q(reported_user__coach_profile__name__icontains=search_query)
        ).distinct()

    return queryset


def get_report_by_id(report_id: str) -> Report:
    """
    Retrieves a single Report by primary key with pre-fetched user relations.
    """
    from django.shortcuts import get_object_or_404
    return get_object_or_404(
        Report.objects.select_related(
            'reporter',
            'reported_user',
            'reporter__profile',
            'reported_user__profile',
            'reporter__coach_profile',
            'reported_user__coach_profile'
        ),
        id=report_id
    )


def resolve_report(report_id: str, resolution_message: Optional[str] = None) -> Report:
    """
    Marks a report as RESOLVED and records the admin's resolution message and timestamp.
    """
    from django.utils import timezone
    report = get_report_by_id(report_id)
    report.status = 'RESOLVED'
    if resolution_message is not None:
        report.resolution_message = resolution_message
    report.resolved_at = timezone.now()
    report.save()
    return report


def get_report_counts() -> dict:
    """
    Returns aggregate counts for all, pending, and resolved reports.
    """
    all_reports_count = Report.objects.count()
    pending_count = Report.objects.filter(status__iexact='pending').count()
    resolved_count = Report.objects.filter(status__iexact='resolved').count()
    return {
        'all_reports_count': all_reports_count,
        'pending_count': pending_count,
        'resolved_count': resolved_count,
    }


REPORT_MODERATION_ACTIONS = (
    'remove_post',
    'remove_comment',
    'hide_post',
    'warn_user',
    'suspend_user',
    'block_user',
    'send_warning',
    'ban_from_group',
    'resolve',
    # Backward compatible alias
    'remove_content',
)


def _resolve_reported_user(report: Report):
    from apps.accounts.models import User

    target_user = report.reported_user
    if target_user is None and report.target_id and (report.target_source or '').upper() in {
        'USER',
        'COACH',
        '',
        'OTHER',
    }:
        target_user = User.objects.filter(id=report.target_id).first()
    return target_user


def _resolve_content_ids(report: Report) -> dict:
    """
    Resolve linked post/comment/group ids for a report.
    """
    from apps.social.models import Post, Comment
    from apps.groups.models import GroupPost

    source = (report.target_source or '').upper()
    target_id = report.target_id
    post_id = None
    comment_id = None
    group_id = None

    if source == 'POST' and target_id:
        post_id = str(target_id)
        gp = GroupPost.objects.filter(post_id=target_id).select_related('group').first()
        if gp:
            group_id = str(gp.group_id)
    elif source == 'COMMENT' and target_id:
        comment_id = str(target_id)
        comment = Comment.objects.filter(id=target_id).select_related('post').first()
        if comment and comment.post_id:
            post_id = str(comment.post_id)
            gp = GroupPost.objects.filter(post_id=comment.post_id).select_related('group').first()
            if gp:
                group_id = str(gp.group_id)
    elif source == 'GROUP' and target_id:
        group_id = str(target_id)

    # Validate existence lightly (ids may point to deleted rows)
    if post_id and not Post.objects.filter(id=post_id).exists():
        post_id = None
    if comment_id and not Comment.objects.filter(id=comment_id).exists():
        comment_id = None

    return {
        'post_id': post_id,
        'comment_id': comment_id,
        'group_id': group_id,
        'target_source': source or 'USER',
    }


def remove_reported_post(report: Report) -> dict:
    from django.db import transaction
    from apps.social.models import Post
    from apps.groups.models import GroupPost

    ids = _resolve_content_ids(report)
    post_id = ids.get('post_id')
    if not post_id:
        raise ValidationError({'action': 'No post id is linked to this report.'})

    post = Post.objects.filter(id=post_id).first()
    if not post:
        raise ValidationError({'target_id': 'Reported post was already deleted or not found.'})

    with transaction.atomic():
        GroupPost.objects.filter(post=post).delete()
        post.delete()
    return {'removed_type': 'POST', 'removed_id': post_id}


def remove_reported_comment(report: Report) -> dict:
    from django.db import transaction
    from apps.social.models import Comment

    ids = _resolve_content_ids(report)
    comment_id = ids.get('comment_id')
    if not comment_id:
        raise ValidationError({'action': 'No comment id is linked to this report.'})

    comment = Comment.objects.filter(id=comment_id).select_related('post').first()
    if not comment:
        raise ValidationError({'target_id': 'Reported comment was already deleted or not found.'})

    post = comment.post
    with transaction.atomic():
        comment.delete()
        if post is not None:
            post.comment_count = post.comments.count()
            post.save(update_fields=['comment_count'])
    return {'removed_type': 'COMMENT', 'removed_id': comment_id}


def hide_reported_post(report: Report) -> dict:
    from apps.social.models import Post

    ids = _resolve_content_ids(report)
    post_id = ids.get('post_id')
    if not post_id:
        raise ValidationError({'action': 'No post id is linked to this report.'})

    post = Post.objects.filter(id=post_id).first()
    if not post:
        raise ValidationError({'target_id': 'Reported post was already deleted or not found.'})

    post.visibility = Post.Visibility.PRIVATE
    post.save(update_fields=['visibility'])
    return {'hidden_type': 'POST', 'hidden_id': post_id, 'visibility': post.visibility}


def warn_reported_user(report: Report) -> dict:
    """
    Soft warning: flag seeker account + send email/notification to the reported user/coach.
    """
    from apps.accounts.models import User
    from apps.user.models import UserProfile
    from apps.coaches.models import CoachProfile
    from apps.dashboard.services.user_management import update_user_status
    from apps.dashboard.services.message_management import send_admin_message

    target_user = _resolve_reported_user(report)
    if target_user is None:
        raise ValidationError({'reported_user': 'No reported user is linked to this report.'})

    role = (getattr(target_user, 'role', '') or '').lower()
    is_coach = role == User.Roles.COACH or CoachProfile.objects.filter(user=target_user).exists()
    warning_body = (
        'You have received a moderation warning regarding a report filed against your account or content.\n\n'
        'Please follow our community guidelines. Further violations may lead to suspension or account restrictions.'
    )

    if is_coach:
        send_admin_message(
            user_type='coach',
            target_id=str(target_user.id),
            message_title='Moderation Warning',
            message_body=warning_body,
        )
        return {
            'warned_type': 'COACH',
            'user_id': str(target_user.id),
            'status': 'warned',
            'message_sent': True,
        }

    update_user_status(
        user_id=str(target_user.id),
        new_status=UserProfile.ProfileStatus.FLAGGED,
    )
    send_admin_message(
        user_type='user',
        target_id=str(target_user.id),
        message_title='Moderation Warning',
        message_body=warning_body,
    )
    return {
        'warned_type': 'USER',
        'user_id': str(target_user.id),
        'status': UserProfile.ProfileStatus.FLAGGED,
        'message_sent': True,
    }


def suspend_reported_user(report: Report) -> dict:
    from apps.accounts.models import User
    from apps.user.models import UserProfile
    from apps.coaches.models import CoachProfile
    from apps.dashboard.services.user_management import update_user_status
    from apps.dashboard.services.coach_management import update_coach_status

    target_user = _resolve_reported_user(report)
    if target_user is None:
        raise ValidationError({'reported_user': 'No reported user is linked to this report.'})

    role = (getattr(target_user, 'role', '') or '').lower()
    if role == User.Roles.COACH or CoachProfile.objects.filter(user=target_user).exists():
        coach = CoachProfile.objects.filter(user=target_user).first()
        update_coach_status(
            coach_profile_id=str(coach.id),
            new_status=CoachProfile.CoachStatus.INACTIVE,
        )
        return {
            'suspended_type': 'COACH',
            'user_id': str(target_user.id),
            'status': CoachProfile.CoachStatus.INACTIVE,
        }

    # Seekers: flag + deactivate login
    update_user_status(
        user_id=str(target_user.id),
        new_status=UserProfile.ProfileStatus.FLAGGED,
    )
    target_user.is_active = False
    target_user.save(update_fields=['is_active'])
    return {
        'suspended_type': 'USER',
        'user_id': str(target_user.id),
        'status': 'suspended',
    }


def block_reported_user(report: Report) -> dict:
    """
    Admin moderation: block the reported user or coach account.
    """
    from apps.accounts.models import User
    from apps.user.models import UserProfile
    from apps.coaches.models import CoachProfile
    from apps.dashboard.services.user_management import update_user_status
    from apps.dashboard.services.coach_management import update_coach_status

    target_user = _resolve_reported_user(report)
    if target_user is None:
        raise ValidationError({'reported_user': 'No reported user is linked to this report.'})

    role = (getattr(target_user, 'role', '') or '').lower()
    if role == User.Roles.COACH or hasattr(target_user, 'coach_profile'):
        coach = getattr(target_user, 'coach_profile', None)
        if coach is None:
            coach = CoachProfile.objects.filter(user=target_user).first()
        if coach is None:
            raise ValidationError({'reported_user': 'Coach profile not found for reported user.'})
        update_coach_status(
            coach_profile_id=str(coach.id),
            new_status=CoachProfile.CoachStatus.BLOCKED,
        )
        return {
            'blocked_type': 'COACH',
            'blocked_id': str(coach.id),
            'user_id': str(target_user.id),
            'status': CoachProfile.CoachStatus.BLOCKED,
        }

    update_user_status(
        user_id=str(target_user.id),
        new_status=UserProfile.ProfileStatus.BLOCKED,
    )
    return {
        'blocked_type': 'USER',
        'blocked_id': str(target_user.id),
        'user_id': str(target_user.id),
        'status': UserProfile.ProfileStatus.BLOCKED,
    }


def send_warning_to_reported_user(report: Report, custom_message: Optional[str] = None) -> dict:
    from apps.accounts.models import User
    from apps.coaches.models import CoachProfile
    from apps.dashboard.services.message_management import send_admin_message

    target_user = _resolve_reported_user(report)
    if target_user is None:
        raise ValidationError({'reported_user': 'No reported user is linked to this report.'})

    role = (getattr(target_user, 'role', '') or '').lower()
    is_coach = role == User.Roles.COACH or CoachProfile.objects.filter(user=target_user).exists()

    # Do not use admin resolution notes as the email body.
    # Those notes are for dashboard audit only (e.g. "Sent warning message from dashboard moderation.").
    candidate = (custom_message or '').strip()
    looks_like_admin_note = candidate.lower().startswith('sent warning') or candidate.lower().startswith(
        'warned'
    )
    body = (
        candidate
        if candidate and not looks_like_admin_note
        else (
            'You have received a moderation warning regarding a report filed against your account or content.\n\n'
            'Please follow our community guidelines. Further violations may lead to suspension or account restrictions.'
        )
    )
    send_admin_message(
        user_type='coach' if is_coach else 'user',
        target_id=str(target_user.id),
        message_title='Moderation Warning',
        message_body=body,
    )
    return {
        'warned_type': 'COACH' if is_coach else 'USER',
        'user_id': str(target_user.id),
        'message_sent': True,
    }


def ban_reported_user_from_group(report: Report) -> dict:
    from apps.groups.models import GroupMembership

    target_user = _resolve_reported_user(report)
    if target_user is None:
        raise ValidationError({'reported_user': 'No reported user is linked to this report.'})

    ids = _resolve_content_ids(report)
    group_id = ids.get('group_id')
    if not group_id:
        raise ValidationError(
            {'action': 'No group is linked to this report, so ban-from-group is unavailable.'}
        )

    membership = GroupMembership.objects.filter(group_id=group_id, user=target_user).first()
    if not membership:
        raise ValidationError({'action': 'Reported user is not a member of the linked group.'})

    membership.delete()
    return {
        'banned_from_group': True,
        'group_id': group_id,
        'user_id': str(target_user.id),
    }


def moderate_report(
    report_id: str,
    action: str,
    resolution_message: Optional[str] = None,
    also_resolve: bool = True,
) -> dict:
    """
    Run a dashboard moderation action on a report.

    Supported actions:
    - remove_post / remove_comment / hide_post
    - warn_user / suspend_user / block_user
    - send_warning / ban_from_group / resolve
    - remove_content (alias: post if POST, comment if COMMENT)
    """
    report = get_report_by_id(report_id)
    normalized = (action or '').strip().lower()
    details: dict = {'action': normalized, 'content_ids': _resolve_content_ids(report)}

    if normalized == 'remove_content':
        source = (report.target_source or '').upper()
        normalized = 'remove_comment' if source == 'COMMENT' else 'remove_post'
        details['action'] = normalized

    if normalized == 'remove_post':
        details.update(remove_reported_post(report))
        default_note = 'Removed reported post.'
    elif normalized == 'remove_comment':
        details.update(remove_reported_comment(report))
        default_note = 'Removed reported comment.'
    elif normalized == 'hide_post':
        details.update(hide_reported_post(report))
        default_note = 'Hid reported post (set to private).'
        # Soft hide usually keeps report open unless admin asks to resolve
        if also_resolve is True and resolution_message is None:
            also_resolve = True
    elif normalized == 'warn_user':
        details.update(warn_reported_user(report))
        default_note = 'Warned/flagged reported account.'
    elif normalized == 'suspend_user':
        details.update(suspend_reported_user(report))
        default_note = 'Suspended reported account.'
    elif normalized == 'block_user':
        details.update(block_reported_user(report))
        default_note = f"Blocked reported {details.get('blocked_type', 'user').lower()}."
    elif normalized == 'send_warning':
        details.update(send_warning_to_reported_user(report, resolution_message))
        default_note = 'Sent warning message to reported account.'
    elif normalized == 'ban_from_group':
        details.update(ban_reported_user_from_group(report))
        default_note = 'Banned reported user from linked group.'
    elif normalized == 'resolve':
        default_note = resolution_message or 'Report resolved by admin.'
    else:
        raise ValidationError(
            {
                'action': (
                    'Invalid action. Use one of: '
                    + ', '.join(a for a in REPORT_MODERATION_ACTIONS if a != 'remove_content')
                )
            }
        )

    if normalized == 'resolve' or also_resolve:
        note = (resolution_message or '').strip() or default_note
        report = resolve_report(report_id=str(report.id), resolution_message=note)
        details['resolved'] = True
        details['resolution_message'] = report.resolution_message
    else:
        details['resolved'] = False

    details['report_id'] = str(report.id)
    details['report_status'] = report.status
    return details


