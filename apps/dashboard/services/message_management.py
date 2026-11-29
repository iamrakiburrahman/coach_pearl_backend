import logging
from typing import Optional, Any
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.conf import settings
from rest_framework.exceptions import ValidationError, NotFound
from apps.accounts.models import User
from apps.coaches.models import CoachProfile
from apps.main.models import Notification, NotificationAttachment

logger = logging.getLogger(__name__)


def _build_admin_email_html(
    *,
    title: str,
    body: str,
    recipient_name: str,
) -> str:
    is_warning = 'warn' in (title or '').lower()
    return render_to_string(
        'dashboard/emails/admin_message.html',
        {
            'title': title,
            'body': body,
            'recipient_name': recipient_name or 'there',
            'is_warning': is_warning,
        },
    )


def send_admin_message(
    user_type: str,
    target_id: Any,
    message_title: str,
    message_body: str,
    attachment: Optional[Any] = None,
    admin_user: Optional[User] = None
) -> dict:
    """
    Sends an email message from the admin dashboard to a target user or coach.
    
    Parameters:
    - user_type: 'user' or 'coach' (case-insensitive)
    - target_id: Target UUID (User.id for 'user', or CoachProfile.id / User.id for 'coach')
    - message_title: Subject/title of the message
    - message_body: Body/content of the message
    - attachment: Optional file attachment
    - admin_user: Authenticated admin user sending the message
    
    Returns:
    - Dictionary with operation results (message, recipient_email, recipient_name, user_type, message_title, has_attachment)
    """
    normalized_type = str(user_type).strip().lower()
    if normalized_type not in ['user', 'coach']:
        raise ValidationError({"user_type": "user_type must be either 'user' or 'coach'."})

    recipient_user: Optional[User] = None
    recipient_email: Optional[str] = None
    recipient_name: str = ""

    if normalized_type == 'user':
        user = User.objects.filter(id=target_id).first()
        if not user:
            raise NotFound({"detail": f"User with ID '{target_id}' not found."})

        recipient_user = user
        recipient_email = user.email
        if hasattr(user, 'profile') and user.profile and user.profile.full_name:
            recipient_name = user.profile.full_name
        elif user.username:
            recipient_name = user.username
        else:
            recipient_name = user.email

    elif normalized_type == 'coach':
        # 1. Look up by CoachProfile.id (which is what coach details API returns)
        coach_profile = CoachProfile.objects.select_related('user').filter(id=target_id).first()

        # 2. If not found by CoachProfile.id, check by CoachProfile.user_id
        if not coach_profile:
            coach_profile = CoachProfile.objects.select_related('user').filter(user_id=target_id).first()

        if coach_profile:
            recipient_user = coach_profile.user
            recipient_email = coach_profile.user.email
            recipient_name = coach_profile.name or coach_profile.user.username or coach_profile.user.email
        else:
            # 3. Fallback: check if target_id corresponds to a User with role='coach'
            coach_user = User.objects.filter(id=target_id, role=User.Roles.COACH).first()
            if not coach_user:
                raise NotFound({"detail": f"Coach with ID '{target_id}' not found."})

            recipient_user = coach_user
            recipient_email = coach_user.email
            recipient_name = coach_user.username or coach_user.email

    if not recipient_email:
        raise ValidationError({"detail": "Recipient does not have a valid email address."})

    from_email = getattr(settings, 'DEFAULT_FROM_EMAIL', None) or 'noreply@coachpearl.com'
    plain_body = (message_body or '').strip()
    html_body = _build_admin_email_html(
        title=message_title,
        body=plain_body,
        recipient_name=recipient_name,
    )

    email = EmailMultiAlternatives(
        subject=message_title,
        body=plain_body,
        from_email=from_email,
        to=[recipient_email],
    )
    email.attach_alternative(html_body, 'text/html')

    has_attachment = False
    if attachment:
        has_attachment = True
        try:
            content = attachment.read()
            content_type = getattr(attachment, 'content_type', 'application/octet-stream')
            email.attach(attachment.name, content, content_type)
            if hasattr(attachment, 'seek'):
                attachment.seek(0)
        except Exception as e:
            logger.warning(f"Failed to read attachment for email: {e}")

    try:
        email.send(fail_silently=False)
    except Exception as exc:
        logger.exception("Failed to dispatch admin email message")
        raise ValidationError({"detail": f"Failed to send email: {str(exc)}"})

    try:
        notification = Notification.objects.create(
            user=recipient_user,
            created_by=admin_user if (admin_user and getattr(admin_user, 'is_authenticated', False)) else None,
            title=message_title,
            body=message_body,
            type='ADMIN_MESSAGE',
            is_read=False
        )
        if attachment:
            NotificationAttachment.objects.create(
                notification=notification,
                file=attachment
            )
    except Exception as e:
        logger.warning(f"Could not persist in-app Notification record: {e}")

    return {
        "message": "Message sent successfully.",
        "recipient_email": recipient_email,
        "recipient_name": recipient_name,
        "user_type": normalized_type,
        "message_title": message_title,
        "has_attachment": has_attachment,
    }
