from typing import Optional
from django.contrib.auth import get_user_model
from django.db.models import Q
from apps.main.models import NotificationSetting, Notification

User = get_user_model()

def get_notification_settings_data() -> NotificationSetting:
    """
    Retrieves the singleton NotificationSetting instance.
    """
    return NotificationSetting.get_settings()

def update_notification_settings_data(validated_data: dict) -> NotificationSetting:
    """
    Updates rule toggles in NotificationSetting.
    """
    settings_instance = NotificationSetting.get_settings()
    for key, value in validated_data.items():
        setattr(settings_instance, key, value)
    settings_instance.save()
    return settings_instance

def trigger_push_notification_for_apps(
    notification: Notification,
    recipient_users,
    title: str,
    body: str,
    poster_url: Optional[str] = None
) -> None:
    """
    Hook to trigger external push notifications for client apps.
    TODO: Complete app push notification dispatch service (e.g., Firebase Cloud Messaging / Apple APNs).
    """
    pass

def create_push_notification_entry(
    created_by,
    description: str,
    poster=None,
    title: Optional[str] = None
) -> Notification:
    """
    Creates a broadcast Push Notification entry in the database, saves individual Notification
    records for every user (excluding admins), and triggers the app push notification hook.
    """
    # 1. Create broadcast/master notification entry
    broadcast_notification = Notification.objects.create(
        created_by=created_by,
        user=None,  # Broadcast push notification entry
        title=title or "Push Notification",
        body=description,
        poster=poster,
        type='PUSH',
        is_read=False
    )

    # 2. Query all target users (excluding admins, staff, and superusers)
    target_users = User.objects.exclude(
        Q(role='admin') | Q(is_staff=True) | Q(is_superuser=True)
    )

    # 3. Create Notification object in database for every non-admin user
    poster_path = broadcast_notification.poster.name if broadcast_notification.poster else None
    user_notifications = [
        Notification(
            user=user,
            created_by=created_by,
            title=broadcast_notification.title,
            body=description,
            poster=poster_path,
            type='PUSH',
            is_read=False
        )
        for user in target_users
    ]
    if user_notifications:
        Notification.objects.bulk_create(user_notifications)

    # 4. Trigger push notification for apps (stays as TODO hook for FCM/APNs integration)
    poster_url = None
    if broadcast_notification.poster and hasattr(broadcast_notification.poster, 'url'):
        try:
            poster_url = broadcast_notification.poster.url
        except Exception:
            poster_url = None

    trigger_push_notification_for_apps(
        notification=broadcast_notification,
        recipient_users=target_users,
        title=broadcast_notification.title,
        body=description,
        poster_url=poster_url
    )

    return broadcast_notification

def get_push_notifications_queryset():
    """
    Returns queryset of broadcast push notifications created by admin.
    """
    return Notification.objects.filter(type='PUSH', user__isnull=True).order_by('-created_at')
