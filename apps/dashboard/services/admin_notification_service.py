from typing import Optional, Dict, Any, List
from django.db.models import Q, QuerySet
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from apps.main.models import AdminNotification


def get_admin_notifications_queryset(
    user,
    search_query: Optional[str] = None,
    is_read_filter: Optional[str] = None,
    notification_type: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None
) -> QuerySet:
    """
    Returns a filtered and ordered queryset of AdminNotification items accessible to the given admin user.
    Includes notifications targeted to this admin user specifically or broadcast (recipient=None).
    """
    queryset = AdminNotification.objects.filter(
        Q(recipient__isnull=True) | Q(recipient=user)
    ).order_by('-created_at')

    # Status / is_read filter
    if is_read_filter is not None and is_read_filter != '':
        is_read_str = str(is_read_filter).strip().lower()
        if is_read_str in ['true', '1', 'read']:
            queryset = queryset.filter(is_read=True)
        elif is_read_str in ['false', '0', 'unread']:
            queryset = queryset.filter(is_read=False)
        elif is_read_str != 'all':
            raise ValidationError({
                "is_read": "Invalid is_read filter. Must be 'true', 'false', or 'all'."
            })

    # Notification type filter
    if notification_type:
        queryset = queryset.filter(notification_type__iexact=notification_type.strip())

    # Date range filters
    if date_from:
        queryset = queryset.filter(created_at__date__gte=date_from)
    if date_to:
        queryset = queryset.filter(created_at__date__lte=date_to)

    # Search filter across title, message, notification_type, and target_id
    if search_query:
        search_query = search_query.strip()
        queryset = queryset.filter(
            Q(title__icontains=search_query) |
            Q(message__icontains=search_query) |
            Q(notification_type__icontains=search_query) |
            Q(target_id__icontains=search_query)
        ).distinct()

    return queryset


def get_admin_notification_counts(user) -> Dict[str, int]:
    """
    Returns summary counters for notifications accessible to the given admin user.
    """
    base_qs = AdminNotification.objects.filter(
        Q(recipient__isnull=True) | Q(recipient=user)
    )
    total_count = base_qs.count()
    unread_count = base_qs.filter(is_read=False).count()
    read_count = base_qs.filter(is_read=True).count()

    return {
        "total_count": total_count,
        "unread_count": unread_count,
        "read_count": read_count,
    }


def get_admin_notification_by_id(notification_id: str, user) -> AdminNotification:
    """
    Retrieves a single AdminNotification by its UUID primary key, verifying accessibility.
    """
    return get_object_or_404(
        AdminNotification.objects.filter(Q(recipient__isnull=True) | Q(recipient=user)),
        id=notification_id
    )


def mark_admin_notification_as_read(notification_id: str, user) -> AdminNotification:
    """
    Marks a single admin notification as read, recording the current timezone timestamp.
    """
    notification = get_admin_notification_by_id(notification_id, user)
    if not notification.is_read:
        notification.is_read = True
        notification.read_at = timezone.now()
        notification.save(update_fields=['is_read', 'read_at', 'updated_at'])
    return notification


def mark_admin_notifications_as_read_bulk(
    user,
    notification_ids: Optional[List[str]] = None,
    mark_all: bool = False
) -> int:
    """
    Marks multiple notifications as read.
    If mark_all is True, marks all accessible unread notifications as read.
    Otherwise, marks all unread notifications whose IDs are in notification_ids.
    Returns the number of notifications updated.
    """
    base_qs = AdminNotification.objects.filter(
        Q(recipient__isnull=True) | Q(recipient=user),
        is_read=False
    )

    if not mark_all:
        if not notification_ids:
            raise ValidationError({
                "notification_ids": "Either mark_all=true or a non-empty notification_ids list must be provided."
            })
        base_qs = base_qs.filter(id__in=notification_ids)

    now = timezone.now()
    updated_count = base_qs.update(is_read=True, read_at=now, updated_at=now)
    return updated_count


def delete_admin_notification(notification_id: str, user) -> bool:
    """
    Deletes a single admin notification.
    """
    notification = get_admin_notification_by_id(notification_id, user)
    notification.delete()
    return True


def delete_admin_notifications_bulk(user, notification_ids: List[str]) -> int:
    """
    Deletes multiple notifications by their IDs.
    Returns the count of deleted notifications.
    """
    if not notification_ids:
        raise ValidationError({
            "notification_ids": "A non-empty list of notification IDs must be provided."
        })

    qs = AdminNotification.objects.filter(
        Q(recipient__isnull=True) | Q(recipient=user),
        id__in=notification_ids
    )
    deleted_count, _ = qs.delete()
    return deleted_count


def create_admin_notification(
    title: str,
    message: str,
    notification_type: str = AdminNotification.NotificationType.SYSTEM,
    recipient=None,
    target_id: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None
) -> AdminNotification:
    """
    Helper function to dispatch a new notification for admins from anywhere in the codebase.
    """
    return AdminNotification.objects.create(
        title=title,
        message=message,
        notification_type=notification_type,
        recipient=recipient,
        target_id=target_id,
        metadata=metadata or {}
    )
