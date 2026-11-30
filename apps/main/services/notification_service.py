from typing import List, Optional
from django.db.models import QuerySet, Q
from django.shortcuts import get_object_or_404
from apps.main.models import Notification


def get_user_notifications_queryset(
    user,
    is_read: Optional[bool] = None,
    notif_type: Optional[str] = None,
    search_query: Optional[str] = None
) -> QuerySet[Notification]:
    """
    Returns queryset of notifications for the given user or coach.
    Ordered by -created_at.
    """
    qs = Notification.objects.filter(user=user).prefetch_related('attachments').order_by('-created_at')

    if is_read is not None:
        qs = qs.filter(is_read=is_read)

    if notif_type:
        qs = qs.filter(type__iexact=notif_type.strip())

    if search_query:
        search_clean = search_query.strip()
        qs = qs.filter(
            Q(title__icontains=search_clean) |
            Q(body__icontains=search_clean)
        )

    return qs


def get_user_unread_notification_count(user) -> int:
    """
    Returns the count of unread notifications for the given user or coach.
    """
    return Notification.objects.filter(user=user, is_read=False).count()


def get_user_notification_detail(user, notification_id) -> Notification:
    """
    Retrieves a single notification belonging to the given user or coach.
    """
    return get_object_or_404(
        Notification.objects.prefetch_related('attachments'),
        id=notification_id,
        user=user
    )


def mark_notification_as_read(user, notification_id) -> Notification:
    """
    Marks a single notification belonging to the user as read.
    """
    notification = get_user_notification_detail(user, notification_id)
    if not notification.is_read:
        notification.is_read = True
        notification.save(update_fields=['is_read'])
    return notification


def mark_user_notifications_as_read_bulk(
    user,
    notification_ids: Optional[List[str]] = None,
    mark_all: bool = False
) -> int:
    """
    Marks notifications as read in bulk for the given user.
    """
    qs = Notification.objects.filter(user=user, is_read=False)
    if not mark_all:
        if not notification_ids:
            return 0
        qs = qs.filter(id__in=notification_ids)

    return qs.update(is_read=True)


def delete_user_notification(user, notification_id) -> bool:
    """
    Deletes a single notification belonging to the user.
    """
    notification = get_user_notification_detail(user, notification_id)
    notification.delete()
    return True


def delete_user_notifications_bulk(user, notification_ids: List[str]) -> int:
    """
    Deletes multiple notifications belonging to the user.
    """
    qs = Notification.objects.filter(user=user, id__in=notification_ids)
    count, _ = qs.delete()
    return count


def create_user_notification(
    user,
    *,
    title: str,
    body: str,
    notif_type: str = 'SYSTEM',
) -> Optional[Notification]:
    """Creates an in-app notification for a user or coach."""
    if not user:
        return None
    return Notification.objects.create(
        user=user,
        title=title[:255],
        body=body,
        type=notif_type[:50],
    )
