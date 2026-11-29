from django.db.models import Q, Prefetch, Sum
from django.utils import timezone
from datetime import timedelta
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import ValidationError
from apps.accounts.models import User
from apps.user.models import UserProfile, Timer, Journal
from apps.coaches.models import BookingSession
from apps.finance.models import ServicePayment
from apps.chat.models import Call, ConversationMessage
from apps.accounts.utils import build_absolute_avatar_url

def get_user_list_data(search_query: str = None, status_filter: str = None):
    """
    Returns a queryset of users with role='user', prefetched with profile and active timers.
    Supports filtering by status (active, flagged, blocked) and searching by name/email.
    """
    active_timers = Timer.objects.filter(completed=False)
    
    queryset = User.objects.filter(role=User.Roles.USER).select_related('profile').prefetch_related(
        Prefetch('profile__timers', queryset=active_timers, to_attr='active_timers')
    ).order_by('-created_at')

    # Apply search filter (name or email)
    if search_query:
        queryset = queryset.filter(
            Q(profile__full_name__icontains=search_query) |
            Q(email__icontains=search_query)
        )

    # Apply status filter
    if status_filter:
        status_filter_lower = status_filter.lower()
        if status_filter_lower in UserProfile.ProfileStatus.values:
            queryset = queryset.filter(profile__status=status_filter_lower)
        elif status_filter_lower != 'all':
            raise ValidationError({"status": f"Invalid status filter. Must be one of {UserProfile.ProfileStatus.values} or 'all'."})

    return queryset

def update_user_status(user_id: str, new_status: str, source: str = None) -> UserProfile:
    """
    Updates the profile status of a user. The user must have the role 'user'.
    If source == 'ai_reports', finds unresolved AI reports for that user and updates is_blocked or is_warned.
    """
    user = get_object_or_404(User, id=user_id, role=User.Roles.USER)
    
    # Ensure UserProfile exists
    profile, created = UserProfile.objects.get_or_create(user=user)

    new_status_lower = new_status.lower()
    if new_status_lower not in UserProfile.ProfileStatus.values:
        raise ValidationError({"status": f"Invalid status. Must be one of {UserProfile.ProfileStatus.values}."})

    profile.status = new_status_lower
    profile.save(update_fields=['status'])

    if new_status_lower == UserProfile.ProfileStatus.BLOCKED:
        user.is_active = False
        user.save(update_fields=['is_active'])
    else:
        user.is_active = True
        user.save(update_fields=['is_active'])

    # If source is ai_reports, update unresolved AI reports for this user
    if source and source.strip().lower() == 'ai_reports':
        from apps.ai.models import AIReport
        if new_status_lower == 'blocked':
            AIReport.objects.filter(user=user, is_resolved=False).update(is_blocked=True)
        elif new_status_lower in ['flagged', 'warned']:
            AIReport.objects.filter(user=user, is_resolved=False).update(is_warned=True)

    return profile


def get_user_management_stats() -> dict:
    """
    Compiles statistics for user management:
    - total_users: total users with role='user'
    - active_today: users with role='user' who logged in within the last 24 hours
    - flagged: users with role='user' and status='flagged'
    - blocked: users with role='user' and status='blocked'
    """
    total_users = User.objects.filter(role=User.Roles.USER).count()

    now = timezone.now()
    active_today = User.objects.filter(
        role=User.Roles.USER,
        last_login__gte=now - timedelta(hours=24)
    ).count()

    flagged = UserProfile.objects.filter(
        user__role=User.Roles.USER,
        status=UserProfile.ProfileStatus.FLAGGED
    ).count()

    blocked = UserProfile.objects.filter(
        user__role=User.Roles.USER,
        status=UserProfile.ProfileStatus.BLOCKED
    ).count()

    return {
        "total_users": total_users,
        "active_today": active_today,
        "flagged": flagged,
        "blocked": blocked
    }

def get_user_details_overview(user_id: str) -> dict:
    """
    Returns the admin dashboard detailed overview of a user (with role='user').
    """
    user = get_object_or_404(User, id=user_id, role=User.Roles.USER)
    profile, _ = UserProfile.objects.get_or_create(user=user)

    # 1. KPIs
    timer = Timer.objects.filter(user_profile=profile, completed=False).first()
    no_contact_days = 0
    if timer and timer.started_at:
        no_contact_days = abs((timezone.now() - timer.started_at).days)

    total_sessions = BookingSession.objects.filter(user=user).count()

    total_spent_data = ServicePayment.objects.filter(user=user, status='SUCCEEDED').aggregate(total=Sum('amount'))
    total_spent = total_spent_data['total'] or 0.00

    # Last active formatter
    last_active_str = "Never"
    if user.last_login:
        diff = timezone.now() - user.last_login
        seconds = diff.total_seconds()
        if seconds < 60:
            last_active_str = "just now"
        else:
            minutes = seconds / 60
            if minutes < 60:
                last_active_str = f"{int(minutes)} min ago"
            else:
                hours = minutes / 60
                if hours < 24:
                    last_active_str = f"{int(hours)} hr ago"
                else:
                    days = diff.days
                    last_active_str = f"{days} day ago" if days == 1 else f"{days} days ago"

    # 2. Activity Overview
    journal_count = Journal.objects.filter(user_profile=profile).count()

    coach_user_ids = User.objects.filter(role=User.Roles.COACH).values_list('id', flat=True)
    text_count = ConversationMessage.objects.filter(
        sender=user,
        conversation__participants__user_id__in=coach_user_ids
    ).distinct().count()

    call_count = Call.objects.filter(
        Q(caller=user, receiver__role=User.Roles.COACH) |
        Q(receiver=user, caller__role=User.Roles.COACH)
    ).count()

    relapse_count = Timer.objects.filter(user_profile=profile, completed=True).count()

    # Last relapse time label
    last_timer = Timer.objects.filter(user_profile=profile, completed=True).order_by('-ended_at').first()
    last_relapsed_str = "Never"
    if last_timer and last_timer.ended_at:
        diff = timezone.now() - last_timer.ended_at
        seconds = diff.total_seconds()
        if seconds < 60:
            rel_str = "just now"
        else:
            minutes = seconds / 60
            if minutes < 60:
                rel_str = f"{int(minutes)} min ago"
            else:
                hours = minutes / 60
                if hours < 24:
                    rel_str = f"{int(hours)} hr ago"
                else:
                    days = diff.days
                    rel_str = f"{days} day ago" if days == 1 else f"{days} days ago"
        last_relapsed_str = f"Last on {rel_str}"

    return {
        "id": user.id,
        "full_name": profile.full_name,
        "email": user.email,
        "avatar": build_absolute_avatar_url(profile.avatar),
        "status": profile.status.capitalize() if profile.status else "Active",
        "join_date": user.joined_at or user.created_at,
        "no_contact_days": no_contact_days,
        "total_sessions": total_sessions,
        "total_spent": total_spent,
        "last_active": last_active_str,
        "activity_overview": {
            "journal_entries": {
                "count": journal_count,
                "label": "Total Entries"
            },
            "total_text_with_coaches": {
                "count": text_count,
                "label": "Total Message"
            },
            "total_call_with_coaches": {
                "count": call_count,
                "label": "Total Entries"
            },
            "time_relapsed": {
                "count": relapse_count,
                "label": last_relapsed_str
            }
        }
    }

def get_user_completed_sessions_queryset(user_id: str):
    """
    Returns a queryset of completed sessions for a user (role='user').
    """
    user = get_object_or_404(User, id=user_id, role=User.Roles.USER)
    return BookingSession.objects.filter(
        user=user, status='COMPLETED'
    ).select_related('coach', 'service', 'schedule').order_by('-schedule__start_time')

def get_user_upcoming_sessions_queryset(user_id: str):
    """
    Returns a queryset of upcoming (pending/confirmed) sessions for a user.
    """
    user = get_object_or_404(User, id=user_id, role=User.Roles.USER)
    return BookingSession.objects.filter(
        user=user, status__in=['PENDING', 'CONFIRMED']
    ).select_related('coach', 'service', 'schedule').order_by('schedule__start_time')

def get_user_payments_queryset(user_id: str):
    """
    Returns a queryset of service payments for a user.
    """
    user = get_object_or_404(User, id=user_id, role=User.Roles.USER)
    return ServicePayment.objects.filter(
        user=user
    ).select_related('booking', 'booking__service', 'coach').order_by('-paid_at')

