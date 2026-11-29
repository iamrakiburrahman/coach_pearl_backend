import datetime
import uuid
from typing import Optional, Dict, Any

from django.conf import settings
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied

from apps.coaches.models import BookingSession
from apps.accounts.utils import build_absolute_avatar_url
from common.agora.generator import generate_agora_rtc_token
from common.agora.rtc_token_builder import Role_Publisher


def join_booking_session(
    user,
    session_id: uuid.UUID,
    uid: Optional[int] = None
) -> Dict[str, Any]:
    """
    Validates permissions and session timeframe for joining an Agora call session.
    Allowed starting 5 minutes before scheduled start time up until scheduled end time.
    Generates an Agora RTC token valid until the session end time.
    """
    booking = get_object_or_404(
        BookingSession.objects.select_related(
            'coach',
            'coach__user',
            'coach__user__profile',
            'user',
            'user__profile',
            'service',
            'schedule'
        ),
        id=session_id
    )

    # 1. Authorization check
    is_coach = (booking.coach.user == user)
    is_client = (booking.user == user)
    is_admin = getattr(user, 'is_staff', False) or (getattr(user, 'role', '') == 'admin')

    if not (is_coach or is_client or is_admin):
        raise PermissionDenied("You do not have permission to join this booking session.")

    # 2. Booking status check
    status_upper = (booking.status or '').upper()
    if status_upper == 'CANCELLED':
        raise serializers.ValidationError({"detail": "This booking session has been cancelled."})
    if status_upper == 'COMPLETED':
        raise serializers.ValidationError({"detail": "This booking session is already completed."})

    # 3. Timeframe window check (5 minutes before start until session end)
    now_dt = timezone.now()
    schedule = booking.schedule
    start_time = schedule.start_time
    end_time = schedule.end_time
    join_window_start = start_time - datetime.timedelta(minutes=5)

    if now_dt < join_window_start:
        starts_in_seconds = max(0, int((start_time - now_dt).total_seconds()))
        can_join_in_seconds = max(0, int((join_window_start - now_dt).total_seconds()))
        raise serializers.ValidationError({
            "detail": "Session cannot be joined yet. You can join starting 5 minutes before the session starts.",
            "can_join_at": join_window_start.isoformat(),
            "session_start_time": start_time.isoformat(),
            "starts_in_seconds": starts_in_seconds,
            "can_join_in_seconds": can_join_in_seconds,
        })

    if now_dt > end_time:
        raise serializers.ValidationError({
            "detail": "This session has already ended.",
            "session_end_time": end_time.isoformat(),
        })

    # 4. Token expiration calculation (valid until session ending time)
    remaining_seconds = max(60, int((end_time - now_dt).total_seconds()))

    # 5. Determine numeric Agora UID
    if uid is not None and uid > 0:
        agora_uid = int(uid)
    else:
        # Generate a stable 31-bit positive integer UID derived from the user's UUID
        agora_uid = int((user.id.int & 0x7FFFFFFF) % 1000000000) + 1

    # 6. Generate Agora RTC Token
    channel_name = f"session_{booking.id}"
    token = generate_agora_rtc_token(
        channel_name=channel_name,
        uid=agora_uid,
        expire_seconds=remaining_seconds,
        role=Role_Publisher
    )

    # Prepare user & coach info
    user_avatar = None
    if hasattr(booking.user, 'profile') and booking.user.profile and getattr(booking.user.profile, 'avatar', None):
        user_avatar = build_absolute_avatar_url(booking.user.profile.avatar)

    user_full_name = getattr(booking.user, 'full_name', '')
    if not user_full_name and hasattr(booking.user, 'profile') and booking.user.profile:
        user_full_name = getattr(booking.user.profile, 'full_name', '') or ''
    if not user_full_name:
        user_full_name = booking.user.email

    coach_avatar = build_absolute_avatar_url(booking.coach.avatar) if booking.coach.avatar else None
    coach_name = booking.coach.name or getattr(booking.coach.user, 'full_name', '') or booking.coach.user.email

    return {
        "session_id": booking.id,
        "channel_name": channel_name,
        "agora_app_id": getattr(settings, 'AGORA_APP_ID', ''),
        "token": token,
        "uid": agora_uid,
        "account": str(user.id),
        "role": "publisher",
        "session_start_time": start_time,
        "session_end_time": end_time,
        "token_expires_at": end_time,
        "remaining_seconds": remaining_seconds,
        "is_coach": is_coach,
        "participant_role": "coach" if is_coach else "user",
        "coach": {
            "id": booking.coach.id,
            "user_id": booking.coach.user.id,
            "name": coach_name,
            "avatar": coach_avatar,
        },
        "user": {
            "id": booking.user.id,
            "email": booking.user.email,
            "full_name": user_full_name,
            "avatar": user_avatar,
        },
        "service": {
            "id": booking.service.id,
            "title": booking.service.title,
            "duration": booking.service.duration,
        }
    }
