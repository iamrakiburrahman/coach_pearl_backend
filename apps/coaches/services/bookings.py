import datetime
import re
import uuid
from django.db import transaction
from django.conf import settings
from django.utils.timezone import make_aware, get_current_timezone, now
from django.shortcuts import get_object_or_404
from decimal import Decimal
from apps.coaches.models import Service, Availability, Unavailability, BookingSession, Schedule
from apps.finance.models import ServicePayment
from apps.main.models import SiteSetting
from rest_framework import serializers, status
from rest_framework.exceptions import APIException, ValidationError, PermissionDenied, NotFound


class CancellationWindowExceededError(APIException):
    status_code = status.HTTP_400_BAD_REQUEST

    def __init__(self, detail: str, cancellation_prior_hours: int):
        self.detail = {
            "detail": detail,
            "cancellation_prior_hours": cancellation_prior_hours,
            "can_cancel": False,
        }


def parse_cancellation_prior_hours(val) -> int:
    """
    Parses a coach's cancellation_prior value (e.g. '72h', '24 hours', '3 days', '48') into integer hours.
    Returns 0 if None, empty, or unparseable.
    """
    if val is None:
        return 0
    if isinstance(val, (int, float)):
        return max(0, int(val))
    val_str = str(val).strip().lower()
    if not val_str:
        return 0

    # Check for days (e.g. "3 days", "3d", "3day")
    day_match = re.search(r'(\d+(?:\.\d+)?)\s*(?:d|day|days)\b', val_str)
    if day_match:
        try:
            return max(0, int(float(day_match.group(1)) * 24))
        except (ValueError, TypeError):
            pass

    # Check for hours (e.g. "72h", "72 hours", "72 hrs", "72hr")
    hour_match = re.search(r'(\d+(?:\.\d+)?)\s*(?:h|hr|hrs|hour|hours)?\b', val_str)
    if hour_match:
        try:
            return max(0, int(float(hour_match.group(1))))
        except (ValueError, TypeError):
            pass

    # Fallback: extract first integer
    fallback_match = re.search(r'\d+', val_str)
    if fallback_match:
        try:
            return max(0, int(fallback_match.group(0)))
        except (ValueError, TypeError):
            pass

    return 0


def check_session_cancellation(booking, now_dt=None) -> tuple[bool, int, str | None]:
    """
    Checks if a booking session can be cancelled.
    Returns (can_cancel, cancellation_prior_hours, reason_if_not).
    """
    if now_dt is None:
        now_dt = now()

    coach = getattr(booking, 'coach', None)
    prior_str = coach.cancellation_prior if coach else None
    hours = parse_cancellation_prior_hours(prior_str)

    if booking.status == 'CANCELLED':
        return False, hours, "Session is already cancelled."
    if booking.status == 'COMPLETED':
        return False, hours, "Cannot cancel a completed session."

    schedule = getattr(booking, 'schedule', None)
    if not schedule or not schedule.start_time:
        return False, hours, "Session schedule not found."

    start_time = schedule.start_time
    if start_time <= now_dt:
        return False, hours, "Cannot cancel a session that has already started or passed."

    if hours > 0:
        min_allowed_time = now_dt + datetime.timedelta(hours=hours)
        if start_time < min_allowed_time:
            return False, hours, f"This session can only be cancelled at least {hours} hours before it begins."

    return True, hours, None

def get_available_slots(service_id: uuid.UUID, selected_date: datetime.date) -> list[dict]:
    """
    Check the duration of the service and list the possible timings with that duration
    in a way that slot doesn't overlap any existing bookings or unavailabilities.
    Only future slot timings are returned.
    """
    # 1. Retrieve the service
    service = get_object_or_404(Service, id=service_id, is_active=True)
    coach = service.coach
    if not coach.verified or coach.status != 'approved' or not coach.user.is_active:
        raise serializers.ValidationError("Coach is not verified or active.")

    duration = service.duration

    if duration <= 0:
        raise serializers.ValidationError("Service duration must be greater than zero.")

    # 2. Get the day of the week for the selected date
    day_of_week = selected_date.strftime('%A').upper()

    # 3. Retrieve weekly availability for this day of week
    availabilities = Availability.objects.filter(coach=coach, day_of_week=day_of_week)
    if not availabilities.exists():
        return []

    # 4. Retrieve specific unavailabilities for the selected date
    unavailabilities = Unavailability.objects.filter(
        coach=coach,
        start_date__lte=selected_date,
        end_date__gte=selected_date
    )

    # 5. Retrieve active bookings for the selected date
    # status is not CANCELLED
    bookings = BookingSession.objects.filter(
        coach=coach,
        schedule__start_time__date__lte=selected_date,
        schedule__end_time__date__gte=selected_date
    ).exclude(status__iexact='CANCELLED').select_related('schedule')

    # Get active Django timezone (defaults to UTC)
    tz = get_current_timezone()
    now_dt = now()

    # 6. Parse unavailability windows for this specific date
    blocked_ranges = []
    for unavail in unavailabilities:
        unavail_start_dt = make_aware(datetime.datetime.combine(selected_date, datetime.time.min), tz)
        unavail_end_dt = make_aware(datetime.datetime.combine(selected_date, datetime.time.max), tz)

        if unavail.start_date == selected_date:
            unavail_start_dt = make_aware(datetime.datetime.combine(selected_date, unavail.start_time), tz)
        if unavail.end_date == selected_date:
            unavail_end_dt = make_aware(datetime.datetime.combine(selected_date, unavail.end_time), tz)
        
        blocked_ranges.append((unavail_start_dt, unavail_end_dt))

    # 7. Parse booking windows
    for booking in bookings:
        blocked_ranges.append((booking.schedule.start_time, booking.schedule.end_time))

    # 8. Generate candidate slots within each availability window
    available_slots = []
    step_minutes = min(30, duration)
    step = datetime.timedelta(minutes=step_minutes)

    for avail in availabilities:
        window_start_dt = make_aware(datetime.datetime.combine(selected_date, avail.start_time), tz)
        window_end_dt = make_aware(datetime.datetime.combine(selected_date, avail.end_time), tz)

        current_slot_start = window_start_dt
        while current_slot_start + datetime.timedelta(minutes=duration) <= window_end_dt:
            slot_end = current_slot_start + datetime.timedelta(minutes=duration)

            # Slot must start in the future
            if current_slot_start > now_dt:
                overlaps = False
                for block_start, block_end in blocked_ranges:
                    if max(current_slot_start, block_start) < min(slot_end, block_end):
                        overlaps = True
                        break
                
                if not overlaps:
                    available_slots.append({
                        "start_time": current_slot_start,
                        "end_time": slot_end
                    })

            current_slot_start += step

    # Sort slots chronologically
    available_slots.sort(key=lambda s: s["start_time"])
    return available_slots


def initiate_booking(
    user,
    service_id: uuid.UUID,
    selected_date: datetime.date,
    start_time: datetime.time,
    payment_mode: str = 'checkout_session',
) -> dict:
    """
    Validates slot availability for a user and registers:
    1. A Schedule object.
    2. A BookingSession object with status PENDING.
    3. A ServicePayment object with status PENDING.
    Returns the created booking, payment details, and a mock stripe checkout URL.
    """
    # 1. Retrieve the service
    service = get_object_or_404(Service, id=service_id, is_active=True)
    coach = service.coach

    if not coach.verified or coach.status != 'approved' or not coach.user.is_active:
        raise serializers.ValidationError("Cannot book a coach who is not verified and approved.")

    from apps.friends.services.friends import is_blocked_bidirectional
    if is_blocked_bidirectional(user, coach.user):
        raise serializers.ValidationError("Cannot book this coach.")

    duration = service.duration

    if duration <= 0:
        raise serializers.ValidationError("Service duration must be greater than zero.")

    # A coach cannot book their own service
    if coach.user == user:
        raise serializers.ValidationError("You cannot book your own service.")

    # 2. Check the date is in the future or today
    now_dt = now()
    if selected_date < now_dt.date():
        raise serializers.ValidationError("Booking date must be today or in the future.")

    # 3. Calculate start and end datetimes
    tz = get_current_timezone()
    start_dt = make_aware(datetime.datetime.combine(selected_date, start_time), tz)
    end_dt = start_dt + datetime.timedelta(minutes=duration)

    # Slot must start in the future
    if start_dt <= now_dt:
        raise serializers.ValidationError("Booking slot start time must be in the future.")

    # 4. Check weekly availability
    day_of_week = selected_date.strftime('%A').upper()
    availabilities = Availability.objects.filter(coach=coach, day_of_week=day_of_week)
    
    fits_availability = False
    for avail in availabilities:
        avail_start_dt = make_aware(datetime.datetime.combine(selected_date, avail.start_time), tz)
        avail_end_dt = make_aware(datetime.datetime.combine(selected_date, avail.end_time), tz)
        if avail_start_dt <= start_dt and end_dt <= avail_end_dt:
            fits_availability = True
            break
            
    if not fits_availability:
        raise serializers.ValidationError("The selected time does not fit the coach's weekly availability.")

    # 5. Check unavailability overlap
    unavailabilities = Unavailability.objects.filter(
        coach=coach,
        start_date__lte=selected_date,
        end_date__gte=selected_date
    )
    for unavail in unavailabilities:
        unavail_start_dt = make_aware(datetime.datetime.combine(selected_date, datetime.time.min), tz)
        unavail_end_dt = make_aware(datetime.datetime.combine(selected_date, datetime.time.max), tz)

        if unavail.start_date == selected_date:
            unavail_start_dt = make_aware(datetime.datetime.combine(selected_date, unavail.start_time), tz)
        if unavail.end_date == selected_date:
            unavail_end_dt = make_aware(datetime.datetime.combine(selected_date, unavail.end_time), tz)

        if max(start_dt, unavail_start_dt) < min(end_dt, unavail_end_dt):
            raise serializers.ValidationError("The selected slot overlaps with the coach's unavailability.")

    # 6. Check existing booking overlap
    bookings = BookingSession.objects.filter(
        coach=coach,
        schedule__start_time__date__lte=selected_date,
        schedule__end_time__date__gte=selected_date
    ).exclude(status__iexact='CANCELLED').select_related('schedule')

    for booking in bookings:
        if max(start_dt, booking.schedule.start_time) < min(end_dt, booking.schedule.end_time):
            # If the same user has an unpaid PENDING booking for this exact slot
            # (e.g. they cancelled or retried PaymentSheet), release it so they can retry.
            if (
                booking.user_id == user.id
                and booking.status.upper() == 'PENDING'
                and booking.schedule.start_time == start_dt
                and booking.schedule.end_time == end_dt
            ):
                booking.status = 'CANCELLED'
                booking.cancellation_reason = 'Superseded by retry checkout'
                booking.save(update_fields=['status', 'cancellation_reason'])
                continue
            raise serializers.ValidationError("The selected slot overlaps with an existing booking.")

    # 7. Create objects in database
    with transaction.atomic():
        schedule = Schedule.objects.create(
            coach=coach,
            title=f"Session: {service.title} with {user.email}",
            start_time=start_dt,
            end_time=end_dt,
            recurring=False
        )

        booking = BookingSession.objects.create(
            coach=coach,
            user=user,
            service=service,
            schedule=schedule,
            status='PENDING'
        )

        transaction_id = f"stripe_session_{uuid.uuid4()}"
        site_setting = SiteSetting.objects.first()
        commission_rate = Decimal(str(site_setting.session_commision)) if site_setting and site_setting.session_commision else Decimal('0.00')
        price_decimal = Decimal(str(service.price))
        platform_fee = (price_decimal * commission_rate) / Decimal('100.00')
        net_amount = price_decimal - platform_fee

        payment = ServicePayment.objects.create(
            booking=booking,
            user=user,
            coach=coach,
            amount=service.price,
            commission_rate=commission_rate,
            platform_fee=platform_fee,
            net_amount=net_amount,
            currency='USD',
            payment_method='stripe',
            transaction_id=transaction_id,
            status='PENDING',
            paid_at=None
        )

    # 8. Create real Stripe payment (PaymentSheet PaymentIntent or Checkout Session)
    frontend_url = getattr(settings, 'FRONTEND_URL', 'http://localhost:3000') or 'http://localhost:3000'
    frontend_url = frontend_url.rstrip('/')

    payment_link = f"https://checkout.stripe.com/pay/{transaction_id}"

    from apps.coaches.services.stripe_connect import get_stripe_client
    try:
        stripe_client = get_stripe_client()
        coach_title = coach.name or (coach.user.email if hasattr(coach, 'user') else "Coach")
        if payment_mode == 'payment_sheet':
            intent = stripe_client.PaymentIntent.create(
                amount=int(price_decimal * 100),
                currency='usd',
                receipt_email=user.email,
                description=f"Coaching Session: {service.title} with {coach_title}",
                payment_method_types=['card'],
                metadata={
                    'booking_id': str(booking.id),
                    'user_id': str(user.id),
                    'coach_id': str(coach.id),
                    'transaction_id': transaction_id,
                    'type': 'booking',
                },
            )
            transaction_id = intent.id
            payment_link = intent.client_secret
        else:
            checkout_session = stripe_client.checkout.Session.create(
                payment_method_types=['card'],
                mode='payment',
                line_items=[{
                    'price_data': {
                        'currency': 'usd',
                        'product_data': {
                            'name': f"Coaching Session: {service.title} with {coach_title}",
                            'description': f"Duration: {service.duration} mins on {selected_date.strftime('%Y-%m-%d')} at {start_time.strftime('%H:%M')}"
                        },
                        'unit_amount': int(service.price * 100),
                    },
                    'quantity': 1,
                }],
                customer_email=user.email,
                client_reference_id=str(booking.id),
                metadata={
                    'booking_id': str(booking.id),
                    'user_id': str(user.id),
                    'coach_id': str(coach.id),
                    'transaction_id': transaction_id,
                    'type': 'booking'
                },
                success_url=f"{frontend_url}/user/bookings/success?session_id={{CHECKOUT_SESSION_ID}}&booking_id={booking.id}",
                cancel_url=f"{frontend_url}/user/bookings/cancel?booking_id={booking.id}",
            )
            transaction_id = checkout_session.id
            payment_link = checkout_session.url or payment_link

        payment.transaction_id = transaction_id
        payment.save(update_fields=['transaction_id'])
    except Exception as e:
        if getattr(settings, 'STRIPE_SECRET_KEY', '').startswith(('sk_test_mock', 'mock')):
            if payment_mode == 'payment_sheet':
                transaction_id = f"pi_mock_{uuid.uuid4().hex}"
                payment_link = f"{transaction_id}_secret_mock"
            else:
                transaction_id = f"cs_mock_{uuid.uuid4().hex}"
                payment_link = f"https://checkout.stripe.com/pay/{transaction_id}"
            payment.transaction_id = transaction_id
            payment.save(update_fields=['transaction_id'])
        else:
            raise serializers.ValidationError({"stripe_error": str(e)})

    return {
        "booking_id": booking.id,
        "amount": service.price,
        "currency": "USD",
        "payment_status": "PENDING",
        "payment_link": payment_link
    }


def confirm_booking_payment(user, booking_id: uuid.UUID) -> dict:
    """
    Verifies a PENDING booking's Stripe payment (PaymentIntent or Checkout Session)
    directly with Stripe and marks the booking CONFIRMED & payment SUCCEEDED
    immediately once Stripe confirms payment succeeded.
    """
    from apps.finance.models import ServicePayment
    from apps.finance.services.stripe_utils import get_stripe, is_mock_stripe
    from apps.finance.services.webhooks import process_mock_payment_webhook

    booking = get_object_or_404(BookingSession, id=booking_id, user=user)
    payment = ServicePayment.objects.filter(booking=booking).order_by('-created_at').first()
    if not payment:
        raise serializers.ValidationError({"detail": "No payment record found for this booking."})

    if booking.status == 'CONFIRMED' and payment.status == 'SUCCEEDED':
        return {
            "booking_id": booking.id,
            "status": booking.status,
            "payment_status": payment.status,
        }

    tx_id = (payment.transaction_id or '').strip()
    if not tx_id:
        raise serializers.ValidationError({"detail": "Missing payment transaction reference."})

    paid = False
    if is_mock_stripe() or tx_id.startswith(('pi_mock_', 'cs_mock_')):
        paid = True
    else:
        st = get_stripe()
        try:
            if tx_id.startswith('pi_'):
                pi = st.PaymentIntent.retrieve(tx_id)
                paid = getattr(pi, 'status', None) == 'succeeded'
            elif tx_id.startswith('cs_'):
                cs = st.checkout.Session.retrieve(tx_id)
                paid = getattr(cs, 'payment_status', None) == 'paid'
        except Exception as e:
            raise serializers.ValidationError({"stripe_error": f"Unable to verify booking payment: {str(e)}"})

    if paid:
        process_mock_payment_webhook(transaction_id=tx_id, status='SUCCEEDED')
        booking.refresh_from_db()
        payment.refresh_from_db()

    return {
        "booking_id": booking.id,
        "status": booking.status,
        "payment_status": payment.status,
    }


def send_upcoming_session_reminders(minutes_before: int = 15) -> int:
    """
    Finds CONFIRMED upcoming sessions starting within `minutes_before` minutes
    that haven't had a reminder sent yet, creates Notification records for both
    the client user and the coach, and marks `reminder_sent=True`.
    """
    from apps.main.models import Notification

    current_time = now()
    window_end = current_time + datetime.timedelta(minutes=minutes_before)

    sent_count = 0
    with transaction.atomic():
        upcoming_bookings = (
            BookingSession.objects.select_for_update(skip_locked=True)
            .select_related('coach', 'coach__user', 'user', 'user__profile', 'service', 'schedule')
            .filter(
                status='CONFIRMED',
                reminder_sent=False,
                schedule__start_time__gt=current_time,
                schedule__start_time__lte=window_end,
            )
        )

        for booking in upcoming_bookings:
            mins_left = max(1, int((booking.schedule.start_time - current_time).total_seconds() // 60) + 1)
            service_title = booking.service.title if booking.service else "Coaching Session"

            coach_name = (
                booking.coach.name
                or (booking.coach.user.username if booking.coach and booking.coach.user else None)
                or (booking.coach.user.email.split('@')[0] if booking.coach and booking.coach.user else "your coach")
            )
            user_profile = getattr(booking.user, 'profile', None)
            client_name = (
                (user_profile.full_name if user_profile and user_profile.full_name else None)
                or booking.user.username
                or booking.user.email.split('@')[0]
            )

            Notification.objects.create(
                user=booking.user,
                title="Upcoming Session Reminder",
                body=f"Your session '{service_title}' with {coach_name} starts in {mins_left} minute(s).",
                type="SESSION_REMINDER",
            )
            if booking.coach and booking.coach.user:
                Notification.objects.create(
                    user=booking.coach.user,
                    title="Upcoming Session Reminder",
                    body=f"Your session '{service_title}' with {client_name} starts in {mins_left} minute(s).",
                    type="SESSION_REMINDER",
                )

            booking.reminder_sent = True
            booking.save(update_fields=['reminder_sent'])
            sent_count += 1

    return sent_count



def get_upcoming_sessions(coach_profile):
    """
    Returns upcoming booking sessions for a coach (CONFIRMED or PENDING, schedule starts in the future).
    """
    return BookingSession.objects.filter(
        coach=coach_profile,
        status__in=['CONFIRMED', 'PENDING'],
        schedule__start_time__gte=now()
    ).select_related('user', 'service', 'schedule').order_by('schedule__start_time')


def get_user_sessions(user, session_filter=None):
    """
    Returns booking sessions for a client user.

    session_filter:
        'upcoming'  - CONFIRMED or PENDING with a future start time
        'completed' - COMPLETED sessions
        'past'      - any session whose scheduled start time has already passed
        'cancelled' - CANCELLED sessions
        None/'all'  - every session the user has booked
    """
    queryset = BookingSession.objects.filter(user=user)

    if session_filter == 'upcoming':
        queryset = queryset.filter(
            status__in=['CONFIRMED', 'PENDING'],
            schedule__start_time__gte=now()
        )
    elif session_filter == 'completed':
        queryset = queryset.filter(status='COMPLETED')
    elif session_filter == 'past':
        queryset = queryset.filter(schedule__start_time__lt=now())
    elif session_filter == 'cancelled':
        queryset = queryset.filter(status='CANCELLED')

    return queryset.select_related('coach', 'user', 'service', 'schedule').order_by('schedule__start_time')


def complete_booking_session(booking_id: uuid.UUID, user=None) -> BookingSession:
    """
    Marks a booking session as COMPLETED and releases pending wallet funds into withdrawable balance.
    Authorized for the session's coach, client user, or admin.
    """
    from apps.coaches.services.wallet import release_booking_earning

    booking = get_object_or_404(
        BookingSession.objects.select_related('coach', 'coach__user', 'user', 'service', 'schedule'),
        id=booking_id
    )

    if user and not user.is_staff:
        # User must be the coach or the client
        if booking.coach.user != user and booking.user != user:
            raise serializers.ValidationError("You do not have permission to complete this session.")

    if booking.status == 'COMPLETED':
        return booking

    with transaction.atomic():
        booking.status = 'COMPLETED'
        booking.save(update_fields=['status'])
        release_booking_earning(booking=booking)

    return booking


def cancel_booking_session(booking_id: uuid.UUID | str, user=None, cancellation_reason: str = None) -> dict:
    """
    Cancels a booking session and transactionally releases the booked slot.
    Enforces the coach's cancellation_prior window server-side.
    """
    booking = BookingSession.objects.select_related('coach', 'coach__user', 'user', 'schedule').filter(id=booking_id).first()
    if not booking:
        raise NotFound("Session not found.")

    if user and not user.is_staff:
        # User must be the client who booked it or the coach
        if booking.user != user and (not booking.coach or booking.coach.user != user):
            raise PermissionDenied("You do not have permission to cancel this session.")

    if booking.status == 'CANCELLED':
        raise ValidationError({"detail": "Session is already cancelled."})

    if booking.status == 'COMPLETED':
        raise ValidationError({"detail": "Cannot cancel a completed session."})

    now_dt = now()
    schedule = booking.schedule
    if not schedule or not schedule.start_time:
        raise ValidationError({"detail": "Session schedule not found."})

    start_time = schedule.start_time
    hours = parse_cancellation_prior_hours(booking.coach.cancellation_prior if booking.coach else None)

    if start_time <= now_dt:
        raise ValidationError({
            "detail": "Cannot cancel a session that has already started or passed.",
            "cancellation_prior_hours": hours,
            "can_cancel": False,
        })

    if hours > 0:
        min_allowed_time = now_dt + datetime.timedelta(hours=hours)
        if start_time < min_allowed_time:
            raise CancellationWindowExceededError(
                detail=f"This session can only be cancelled at least {hours} hours before it begins.",
                cancellation_prior_hours=hours,
            )

    with transaction.atomic():
        booking.status = 'CANCELLED'
        booking.cancelled_at = now_dt
        if cancellation_reason:
            booking.cancellation_reason = cancellation_reason
        booking.save(update_fields=['status', 'cancelled_at', 'cancellation_reason'])

        # Cancel any pending payments
        from apps.finance.models import ServicePayment
        ServicePayment.objects.filter(booking=booking, status='PENDING').update(status='CANCELED')

        try:
            from apps.dashboard.services.admin_notification_service import create_admin_notification
            from apps.main.models import AdminNotification
            coach_title = booking.coach.name if booking.coach else 'Unknown Coach'
            client_title = booking.user.email if booking.user else 'Unknown Client'
            create_admin_notification(
                title=f"Session Cancelled: #{str(booking.id)[:8]}",
                message=f"Session between {client_title} and {coach_title} was cancelled. Reason: {cancellation_reason or 'No reason provided'}.",
                notification_type=AdminNotification.NotificationType.SESSION,
                target_id=str(booking.id),
                metadata={
                    "booking_id": str(booking.id),
                    "coach_id": str(booking.coach_id) if booking.coach_id else None,
                    "user_id": str(booking.user_id) if booking.user_id else None,
                    "cancellation_reason": cancellation_reason
                }
            )
        except Exception:
            pass


    released_slot = None
    if schedule:
        released_slot = {
            "start_time": schedule.start_time.isoformat(),
            "end_time": schedule.end_time.isoformat(),
        }

    return {
        "id": str(booking.id),
        "status": "CANCELLED",
        "cancelled_at": booking.cancelled_at.isoformat() if booking.cancelled_at else now_dt.isoformat(),
        "released_slot": released_slot,
        "cancellation_reason": booking.cancellation_reason,
    }




