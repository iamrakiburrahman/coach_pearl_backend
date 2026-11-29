from typing import Optional
from django.db.models import QuerySet, Q
from django.contrib.auth import get_user_model
from rest_framework.exceptions import NotFound, ValidationError
from apps.ai.models import AIReport

User = get_user_model()


def list_ai_reports(
    user_type: Optional[str] = None,
    is_resolved: Optional[bool] = None,
    search: Optional[str] = None
) -> QuerySet[AIReport]:
    """
    Retrieve all AI reports with optional filtering by user_type, resolved status, and search term.
    """
    queryset = AIReport.objects.select_related('user', 'user__profile', 'user__coach_profile').all().order_by('-created_at')

    if user_type:
        queryset = queryset.filter(user_type=user_type.lower())

    if is_resolved is not None:
        queryset = queryset.filter(is_resolved=is_resolved)

    if search:
        queryset = queryset.filter(
            Q(message__icontains=search) |
            Q(user__email__icontains=search) |
            Q(user__username__icontains=search) |
            Q(user__profile__full_name__icontains=search) |
            Q(user__coach_profile__name__icontains=search)
        )

    return queryset


def create_ai_report(
    user,
    message: str,
    user_type: Optional[str] = None,
    reported_item_type: Optional[str] = None,
    reported_item_id: Optional[str] = None
) -> AIReport:
    """
    Create a new AI-generated report for an infraction.
    """
    if not message or not message.strip():
        raise ValidationError({"message": "Report message cannot be empty."})

    if not isinstance(user, User):
        try:
            user = User.objects.get(id=user)
        except (User.DoesNotExist, ValueError):
            raise ValidationError({"user": "Valid user instance or user ID is required."})

    # Infer user_type if not provided
    if not user_type:
        user_type = getattr(user, 'role', 'user') or 'user'
        if user_type not in ['coach', 'user']:
            user_type = 'user'

    report = AIReport.objects.create(
        user=user,
        user_type=user_type.lower(),
        message=message.strip(),
        reported_item_type=reported_item_type,
        reported_item_id=str(reported_item_id) if reported_item_id else None
    )
    return report


def get_ai_report_by_id(report_id: str) -> AIReport:
    """
    Retrieve a single AI report by its UUID.
    """
    try:
        return AIReport.objects.select_related('user', 'user__profile', 'user__coach_profile').get(id=report_id)
    except (AIReport.DoesNotExist, ValueError):
        raise NotFound(detail=f"AI Report with id '{report_id}' not found.")


def update_ai_report_status(report_id: str, is_resolved: bool) -> AIReport:
    """
    Update the resolution status of an AI report.
    """
    report = get_ai_report_by_id(report_id)
    report.is_resolved = is_resolved
    report.save(update_fields=['is_resolved', 'updated_at'])
    return report


def resolve_ai_report(report_id: str, resolution_note: Optional[str] = None) -> AIReport:
    """
    Marks an AI report as resolved with optional admin resolution note and timestamp.
    """
    from django.utils import timezone
    report = get_ai_report_by_id(report_id)
    report.is_resolved = True
    if resolution_note is not None:
        report.resolution_note = resolution_note.strip() if resolution_note else None
    report.resolved_at = timezone.now()
    report.save(update_fields=['is_resolved', 'resolution_note', 'resolved_at', 'updated_at'])
    return report


def send_ai_report_warning(
    report_id: str,
    warning_message: str,
    subject: Optional[str] = None,
    source: Optional[str] = None
) -> dict:
    """
    Sends a warning email to the reported user's email address and updates is_warned on AIReport.
    If source == 'ai_reports', updates all unresolved AI reports for that user.
    """
    from django.conf import settings
    from django.core.mail import send_mail

    report = get_ai_report_by_id(report_id)
    user = report.user
    if not user or not user.email:
        raise ValidationError({"user": "Reported user does not have a valid email address."})

    if not warning_message or not warning_message.strip():
        raise ValidationError({"message": "Warning message cannot be empty."})

    email_subject = subject.strip() if subject and subject.strip() else "Account Policy Warning - Coach Pearl"

    send_mail(
        subject=email_subject,
        message=warning_message.strip(),
        from_email=getattr(settings, 'DEFAULT_FROM_EMAIL', None) or 'noreply@coachpearl.com',
        recipient_list=[user.email],
        fail_silently=False,
    )

    # Update is_warned on this report
    report.is_warned = True
    report.save(update_fields=['is_warned', 'updated_at'])

    # If source is ai_reports, update all unresolved reports for this user
    if source and source.strip().lower() == 'ai_reports':
        AIReport.objects.filter(user=user, is_resolved=False).update(is_warned=True)

    return {
        "report_id": str(report.id),
        "user_email": user.email,
        "subject": email_subject,
        "message": warning_message.strip(),
        "is_warned": True,
        "sent": True
    }



def delete_ai_report(report_id: str) -> None:
    """
    Delete an AI report by its UUID.
    """
    report = get_ai_report_by_id(report_id)
    report.delete()


