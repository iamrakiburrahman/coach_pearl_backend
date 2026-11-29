import datetime
import uuid
from typing import Optional

from django.conf import settings
from django.db import transaction
from django.db.models import QuerySet
from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from apps.coaches.models import (
    Availability,
    BookingRescheduleRequest,
    BookingSession,
    CoachProfile,
    Schedule,
    Service,
    Unavailability,
)


def validate_reschedule_slot(
    coach: CoachProfile,
    service: Service,
    desired_start_dt: datetime.datetime,
    desired_end_dt: datetime.datetime,
    exclude_booking_id: Optional[uuid.UUID] = None,
) -> None:
    """
    Validates that the desired reschedule time window:
    1. Starts in the future.
    2. Matches service duration.
    3. Fits within the coach's weekly Availability.
    4. Does not overlap with the coach's Unavailability windows.
    5. Does not overlap with any active BookingSession schedules.
    """
    now_dt = timezone.now()
    if desired_start_dt <= now_dt:
        raise ValidationError({"detail": "Reschedule slot start time must be in the future."})

    expected_duration = datetime.timedelta(minutes=service.duration)
    if desired_end_dt - desired_start_dt != expected_duration:
        raise ValidationError({"detail": f"Slot duration must match service duration ({service.duration} minutes)."})

    selected_date = desired_start_dt.date()
    tz = timezone.get_current_timezone()

    # 1. Weekly Availability check
    day_of_week = selected_date.strftime('%A').upper()
    availabilities = Availability.objects.filter(coach=coach, day_of_week=day_of_week)

    fits_availability = False
    for avail in availabilities:
        avail_start_dt = timezone.make_aware(datetime.datetime.combine(selected_date, avail.start_time), tz)
        avail_end_dt = timezone.make_aware(datetime.datetime.combine(selected_date, avail.end_time), tz)
        if avail_start_dt <= desired_start_dt and desired_end_dt <= avail_end_dt:
            fits_availability = True
            break

    if not fits_availability:
        raise ValidationError({"detail": "The selected time does not fit the coach's weekly availability."})

    # 2. Unavailability overlap check
    unavailabilities = Unavailability.objects.filter(
        coach=coach,
        start_date__lte=selected_date,
        end_date__gte=selected_date,
    )
    for unavail in unavailabilities:
        unavail_start_dt = timezone.make_aware(datetime.datetime.combine(selected_date, datetime.time.min), tz)
        unavail_end_dt = timezone.make_aware(datetime.datetime.combine(selected_date, datetime.time.max), tz)

        if unavail.start_date == selected_date:
            unavail_start_dt = timezone.make_aware(datetime.datetime.combine(selected_date, unavail.start_time), tz)
        if unavail.end_date == selected_date:
            unavail_end_dt = timezone.make_aware(datetime.datetime.combine(selected_date, unavail.end_time), tz)

        if max(desired_start_dt, unavail_start_dt) < min(desired_end_dt, unavail_end_dt):
            raise ValidationError({"detail": "The selected slot overlaps with the coach's unavailability."})

    # 3. Existing active bookings overlap check
    active_bookings = BookingSession.objects.filter(
        coach=coach,
        schedule__start_time__date__lte=selected_date,
        schedule__end_time__date__gte=selected_date,
    ).exclude(status__iexact='CANCELLED').select_related('schedule')

    if exclude_booking_id:
        active_bookings = active_bookings.exclude(id=exclude_booking_id)

    for active_b in active_bookings:
        if not active_b.schedule:
            continue
        if max(desired_start_dt, active_b.schedule.start_time) < min(desired_end_dt, active_b.schedule.end_time):
            raise ValidationError({"detail": "The selected slot overlaps with an existing booking."})


def create_reschedule_request(
    user,
    booking_id: uuid.UUID | str,
    selected_date: datetime.date,
    start_time: datetime.time,
    reason: Optional[str] = None,
) -> BookingRescheduleRequest:
    """
    Creates a new BookingRescheduleRequest for a client user's upcoming session.
    """
    booking = BookingSession.objects.select_related(
        'coach', 'coach__user', 'user', 'user__profile', 'service', 'schedule'
    ).filter(id=booking_id).first()

    if not booking:
        raise NotFound("Session not found.")

    if booking.user != user and not getattr(user, 'is_staff', False):
        raise PermissionDenied("You do not have permission to reschedule this session.")

    if booking.status == 'CANCELLED':
        raise ValidationError({"detail": "Cannot reschedule a cancelled session."})
    if booking.status == 'COMPLETED':
        raise ValidationError({"detail": "Cannot reschedule a completed session."})
    if booking.status not in ['CONFIRMED', 'PENDING']:
        raise ValidationError({"detail": f"Cannot reschedule session with status {booking.status}."})

    now_dt = timezone.now()
    schedule = booking.schedule
    if not schedule or not schedule.start_time:
        raise ValidationError({"detail": "Session schedule not found."})

    if schedule.start_time <= now_dt:
        raise ValidationError({"detail": "Cannot reschedule a session that has already started or passed."})

    # Ensure no other pending reschedule request exists for this session
    pending_exists = BookingRescheduleRequest.objects.filter(
        booking=booking,
        status=BookingRescheduleRequest.RescheduleStatus.PENDING,
    ).exists()
    if pending_exists:
        raise ValidationError({"detail": "A reschedule request is already pending for this session."})

    # Calculate desired start and end times
    tz = timezone.get_current_timezone()
    desired_start_dt = timezone.make_aware(datetime.datetime.combine(selected_date, start_time), tz)
    desired_end_dt = desired_start_dt + datetime.timedelta(minutes=booking.service.duration)

    # Validate slot against coach availability and conflicts
    validate_reschedule_slot(
        coach=booking.coach,
        service=booking.service,
        desired_start_dt=desired_start_dt,
        desired_end_dt=desired_end_dt,
        exclude_booking_id=booking.id,
    )

    with transaction.atomic():
        reschedule_req = BookingRescheduleRequest.objects.create(
            booking=booking,
            requested_by=user,
            original_start_time=schedule.start_time,
            original_end_time=schedule.end_time,
            desired_start_time=desired_start_dt,
            desired_end_time=desired_end_dt,
            reason=reason,
            status=BookingRescheduleRequest.RescheduleStatus.PENDING,
        )

        # Notify coach
        try:
            from apps.main.models import Notification
            client_name = getattr(getattr(user, 'profile', None), 'full_name', None) or user.email
            formatted_dt = desired_start_dt.strftime('%B %d, %Y at %I:%M %p')
            Notification.objects.create(
                user=booking.coach.user,
                created_by=user,
                title="Session Reschedule Request",
                body=f"{client_name} requested to reschedule session '{booking.service.title}' to {formatted_dt}.",
                type="SESSION_RESCHEDULE",
            )
        except Exception:
            pass

    return reschedule_req


def get_coach_reschedule_requests(coach_user, status_filter: Optional[str] = None) -> QuerySet[BookingRescheduleRequest]:
    """
    Returns the queryset of reschedule requests for sessions associated with the given coach.
    """
    coach_profile = getattr(coach_user, 'coach_profile', None)
    if not coach_profile:
        return BookingRescheduleRequest.objects.none()

    qs = BookingRescheduleRequest.objects.filter(
        booking__coach=coach_profile
    ).select_related(
        'booking',
        'booking__coach',
        'booking__user',
        'booking__user__profile',
        'booking__service',
        'booking__schedule',
        'requested_by',
        'requested_by__profile',
    )

    if status_filter and status_filter.lower() != 'all':
        qs = qs.filter(status__iexact=status_filter.strip())

    return qs.order_by('-created_at')


def get_user_reschedule_requests(user, status_filter: Optional[str] = None) -> QuerySet[BookingRescheduleRequest]:
    """
    Returns the queryset of reschedule requests created by the given user.
    """
    qs = BookingRescheduleRequest.objects.filter(
        requested_by=user
    ).select_related(
        'booking',
        'booking__coach',
        'booking__coach__user',
        'booking__coach__user__profile',
        'booking__service',
        'booking__schedule',
    )

    if status_filter and status_filter.lower() != 'all':
        qs = qs.filter(status__iexact=status_filter.strip())

    return qs.order_by('-created_at')


def accept_reschedule_request(coach_user, request_id: uuid.UUID | str) -> BookingRescheduleRequest:
    """
    Accepts a pending reschedule request, moving the session schedule to the requested time.
    """
    reschedule_req = BookingRescheduleRequest.objects.select_related(
        'booking',
        'booking__coach',
        'booking__coach__user',
        'booking__user',
        'booking__service',
        'booking__schedule',
    ).filter(id=request_id).first()

    if not reschedule_req:
        raise NotFound("Reschedule request not found.")

    if reschedule_req.booking.coach.user != coach_user and not getattr(coach_user, 'is_staff', False):
        raise PermissionDenied("You do not have permission to manage this reschedule request.")

    if reschedule_req.status != BookingRescheduleRequest.RescheduleStatus.PENDING:
        raise ValidationError({"detail": f"Cannot accept a request with status '{reschedule_req.status}'."})

    booking = reschedule_req.booking
    if booking.status in ['CANCELLED', 'COMPLETED']:
        raise ValidationError({"detail": f"Cannot accept reschedule because session is already {booking.status.lower()}."})

    now_dt = timezone.now()
    with transaction.atomic():
        # Re-validate slot to ensure no race condition / double-booking
        validate_reschedule_slot(
            coach=booking.coach,
            service=booking.service,
            desired_start_dt=reschedule_req.desired_start_time,
            desired_end_dt=reschedule_req.desired_end_time,
            exclude_booking_id=booking.id,
        )

        schedule = booking.schedule
        schedule.start_time = reschedule_req.desired_start_time
        schedule.end_time = reschedule_req.desired_end_time
        schedule.save(update_fields=['start_time', 'end_time'])

        reschedule_req.status = BookingRescheduleRequest.RescheduleStatus.ACCEPTED
        reschedule_req.responded_at = now_dt
        reschedule_req.save(update_fields=['status', 'responded_at', 'updated_at'])

        # Notify client
        try:
            from apps.main.models import Notification
            coach_title = booking.coach.name or coach_user.email
            formatted_dt = schedule.start_time.strftime('%B %d, %Y at %I:%M %p')
            Notification.objects.create(
                user=booking.user,
                created_by=coach_user,
                title="Reschedule Request Accepted",
                body=f"{coach_title} accepted your reschedule request for '{booking.service.title}'. New time: {formatted_dt}.",
                type="SESSION_RESCHEDULE_ACCEPTED",
            )
        except Exception:
            pass

    return reschedule_req


def reject_reschedule_request(
    coach_user,
    request_id: uuid.UUID | str,
    reason: Optional[str] = None,
) -> BookingRescheduleRequest:
    """
    Rejects a pending reschedule request. The session remains scheduled at its original time.
    """
    reschedule_req = BookingRescheduleRequest.objects.select_related(
        'booking',
        'booking__coach',
        'booking__coach__user',
        'booking__user',
        'booking__service',
    ).filter(id=request_id).first()

    if not reschedule_req:
        raise NotFound("Reschedule request not found.")

    if reschedule_req.booking.coach.user != coach_user and not getattr(coach_user, 'is_staff', False):
        raise PermissionDenied("You do not have permission to manage this reschedule request.")

    if reschedule_req.status != BookingRescheduleRequest.RescheduleStatus.PENDING:
        raise ValidationError({"detail": f"Cannot reject a request with status '{reschedule_req.status}'."})

    now_dt = timezone.now()
    with transaction.atomic():
        reschedule_req.status = BookingRescheduleRequest.RescheduleStatus.REJECTED
        reschedule_req.reject_reason = reason
        reschedule_req.responded_at = now_dt
        reschedule_req.save(update_fields=['status', 'reject_reason', 'responded_at', 'updated_at'])

        # Notify client
        try:
            from apps.main.models import Notification
            coach_title = reschedule_req.booking.coach.name or coach_user.email
            reason_text = f" Reason: {reason}" if reason else ""
            Notification.objects.create(
                user=reschedule_req.booking.user,
                created_by=coach_user,
                title="Reschedule Request Declined",
                body=f"{coach_title} declined your reschedule request for '{reschedule_req.booking.service.title}'.{reason_text}",
                type="SESSION_RESCHEDULE_REJECTED",
            )
        except Exception:
            pass

    return reschedule_req


def cancel_user_reschedule_request(user, request_id: uuid.UUID | str) -> BookingRescheduleRequest:
    """
    Allows the client user to cancel their own pending reschedule request.
    """
    reschedule_req = BookingRescheduleRequest.objects.select_related(
        'booking',
        'requested_by',
    ).filter(id=request_id).first()

    if not reschedule_req:
        raise NotFound("Reschedule request not found.")

    if reschedule_req.requested_by != user and not getattr(user, 'is_staff', False):
        raise PermissionDenied("You do not have permission to cancel this reschedule request.")

    if reschedule_req.status != BookingRescheduleRequest.RescheduleStatus.PENDING:
        raise ValidationError({"detail": f"Cannot cancel a request with status '{reschedule_req.status}'."})

    reschedule_req.status = BookingRescheduleRequest.RescheduleStatus.CANCELLED
    reschedule_req.save(update_fields=['status', 'updated_at'])
    return reschedule_req
