from typing import Optional, Any
from django.shortcuts import get_object_or_404
from django.db import transaction
from django.db.models import Q, Avg, Count, Exists, OuterRef, Value, BooleanField
from apps.coaches.models import CoachProfile, CoachCertification, Availability, Unavailability, Service, CoachReview, BookingSession

def get_or_create_coach_profile(user):
    """
    Get or create a CoachProfile for the given user.
    """
    coach_profile, _ = CoachProfile.objects.get_or_create(user=user)
    return coach_profile


def add_certification(coach_profile, file, name=None):
    """
    Add a new certification for the coach profile.
    """
    return CoachCertification.objects.create(
        coach_profile=coach_profile,
        file=file,
        name=name
    )


def delete_certification(user, certification_id):
    """
    Delete a certification associated with the user's coach profile.
    """
    certification = get_object_or_404(CoachCertification, id=certification_id, coach_profile__user=user)
    certification.delete()


def add_availability(coach_profile, day_of_week, start_time, end_time):
    """
    Add a new availability slot for the coach.
    """
    # Normalize day_of_week to uppercase
    day_upper = day_of_week.upper()
    return Availability.objects.create(
        coach=coach_profile,
        day_of_week=day_upper,
        start_time=start_time,
        end_time=end_time
    )


def delete_availability(user, availability_id):
    """
    Delete an availability slot associated with the user's coach profile.
    """
    availability = get_object_or_404(Availability, id=availability_id, coach__user=user)
    availability.delete()


def add_unavailability(coach_profile, start_date, end_date, start_time, end_time):
    """
    Add a new unavailability period for the coach.
    """
    return Unavailability.objects.create(
        coach=coach_profile,
        start_date=start_date,
        end_date=end_date,
        start_time=start_time,
        end_time=end_time
    )


def delete_unavailability(user, unavailability_id):
    """
    Delete an unavailability period associated with the user's coach profile.
    """
    unavailability = get_object_or_404(Unavailability, id=unavailability_id, coach__user=user)
    unavailability.delete()


def bulk_sync_services(coach_profile, services_data, serializer_class):
    """
    Bulk update, create, and delete services for a coach.
    """
    updated_services = []
    provided_ids = []

    with transaction.atomic():
        for item in services_data:
            service_id = item.get('id')
            if service_id:
                # Update existing service
                service = get_object_or_404(Service, id=service_id, coach=coach_profile)
                serializer = serializer_class(service, data=item, partial=True)
            else:
                # Create a new service
                serializer = serializer_class(data=item)

            serializer.is_valid(raise_exception=True)
            service_obj = serializer.save(coach=coach_profile)
            updated_services.append(service_obj)
            provided_ids.append(str(service_obj.id))

        # Delete any services not included in the list
        Service.objects.filter(coach=coach_profile).exclude(id__in=provided_ids).delete()

    return updated_services

def get_coach_list(query: Optional[str] = None, user: Optional[Any] = None):
    """
    Retrieve a list of verified and approved coaches with their profiles.
    Excludes unverified, pending, rejected, or blocked coaches, and excludes
    coaches in a mutual block relationship with the requesting user.
    Optionally filters by search query and annotates has_booked_before for the given user.
    """
    queryset = CoachProfile.objects.filter(
        verified=True,
        status=CoachProfile.CoachStatus.APPROVED,
        user__is_active=True
    ).select_related('user')

    if query:
        print(f"Searching for coaches with query: {query}")
        queryset = queryset.filter(
            Q(user__username__icontains=query) |
            Q(name__icontains=query) |
            Q(location__icontains=query) |
            Q(description__icontains=query) |
            Q(specialties__icontains=query) |
            Q(coaching_styles__icontains=query) |
            Q(bio__icontains=query)
        )

    if user and getattr(user, 'is_authenticated', False):
        from apps.friends.services.friends import get_blocked_user_ids
        blocked_ids = get_blocked_user_ids(user)
        if blocked_ids:
            queryset = queryset.exclude(user__id__in=blocked_ids)

        bookings_subquery = BookingSession.objects.filter(
            coach=OuterRef('pk'),
            user=user
        )
        queryset = queryset.annotate(
            has_booked_before=Exists(bookings_subquery)
        )
    else:
        queryset = queryset.annotate(
            has_booked_before=Value(False, output_field=BooleanField())
        )

    return queryset.order_by('-created_at')


def create_coach_review(user, coach_user_id, rating, review_text=""):
    """
    Create a review for a coach and update the coach's profile stats.
    Requires coach to be verified and approved, no block relationship, and
    requires the user to have completed at least one booking session with the coach.
    """
    from rest_framework import serializers
    from apps.friends.services.friends import is_blocked_bidirectional

    if user.role != 'user':
        raise serializers.ValidationError("Only users with role 'user' can review coaches.")

    coach_profile = get_object_or_404(CoachProfile, user_id=coach_user_id)

    if not coach_profile.verified or coach_profile.status != CoachProfile.CoachStatus.APPROVED or not coach_profile.user.is_active:
        raise serializers.ValidationError("Reviews can only be submitted for verified, approved coaches.")

    if coach_profile.user == user:
        raise serializers.ValidationError("You cannot review yourself.")

    if is_blocked_bidirectional(user, coach_profile.user):
        raise serializers.ValidationError("Cannot review a blocked coach.")

    has_completed_session = BookingSession.objects.filter(
        coach=coach_profile,
        user=user,
        status='COMPLETED'
    ).exists()
    if not has_completed_session:
        raise serializers.ValidationError("You can only review coaches with whom you have completed a session.")

    if CoachReview.objects.filter(coach=coach_profile, user=user).exists():
        raise serializers.ValidationError("You have already reviewed this coach.")

    with transaction.atomic():
        review = CoachReview.objects.create(
            coach=coach_profile,
            user=user,
            rating=rating,
            review=review_text
        )

        # Recalculate stats
        stats = CoachReview.objects.filter(coach=coach_profile).aggregate(
            avg_rating=Avg('rating'),
            count=Count('id')
        )
        coach_profile.rating = round(stats['avg_rating'], 2) if stats['avg_rating'] is not None else 0.0
        coach_profile.total_reviews = stats['count'] or 0
        coach_profile.save(update_fields=['rating', 'total_reviews'])

    return review


def get_coach_review_stats(coach_user_id):
    """
    Get rating statistics (total count and average) for a coach.
    """
    coach_profile = get_object_or_404(CoachProfile, user_id=coach_user_id)
    stats = CoachReview.objects.filter(coach=coach_profile).aggregate(
        total_ratings=Count('id'),
        average_rating=Avg('rating')
    )
    total_ratings = stats['total_ratings'] or 0
    average_rating = round(stats['average_rating'], 2) if stats['average_rating'] is not None else 0.0
    return {
        'total_ratings': total_ratings,
        'average_rating': average_rating
    }


def get_coach_earning_stats(coach_profile: CoachProfile) -> dict:
    """
    Get earning stats for a coach:
    - net_earning_this_month
    - lifetime_earning
    - average_rating
    - total_rating
    - total_minutes_coached
    """
    from django.utils.timezone import now
    from django.db.models import Sum
    from apps.finance.models import ServicePayment
    from apps.coaches.models import BookingSession

    current_time = now()
    start_of_month = current_time.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

    # Net earning this month (payments that succeeded in this calendar month)
    net_earning_this_month = ServicePayment.objects.filter(
        coach=coach_profile,
        status='SUCCEEDED',
        paid_at__gte=start_of_month
    ).aggregate(total=Sum('amount'))['total'] or 0.00

    # Lifetime earning
    lifetime_earning = ServicePayment.objects.filter(
        coach=coach_profile,
        status='SUCCEEDED'
    ).aggregate(total=Sum('amount'))['total'] or 0.00

    # Average rating and total reviews (count)
    average_rating = float(coach_profile.rating)
    total_rating = coach_profile.total_reviews

    # Total minutes coached (count of duration of completed booking sessions)
    total_minutes_coached = BookingSession.objects.filter(
        coach=coach_profile,
        status='COMPLETED'
    ).aggregate(total=Sum('service__duration'))['total'] or 0

    return {
        'net_earning_this_month': float(net_earning_this_month),
        'lifetime_earning': float(lifetime_earning),
        'average_rating': average_rating,
        'total_rating': total_rating,
        'total_minutes_coached': total_minutes_coached
    }


def get_coach_monthly_earnings(coach_profile: CoachProfile, year: int, month: int) -> dict:
    """
    Get monthly earnings data for a coach.
    Returns:
    - month: selected month number
    - month_name: name of the month (e.g. "April")
    - year: selected year number
    - earnings: list of earning details for display
    """
    import calendar
    from django.utils.timezone import localtime
    from apps.finance.models import ServicePayment

    payments = ServicePayment.objects.filter(
        coach=coach_profile,
        status='SUCCEEDED',
        booking__schedule__start_time__year=year,
        booking__schedule__start_time__month=month
    ).select_related(
        'booking',
        'booking__schedule',
        'booking__service',
        'user',
        'user__profile'
    ).order_by('booking__schedule__start_time')

    earnings_list = []
    for payment in payments:
        booking = payment.booking
        schedule = booking.schedule
        service = booking.service
        client = payment.user

        client_name = client.email
        client_avatar = None
        try:
            if hasattr(client, 'profile') and client.profile:
                client_name = client.profile.full_name or client.email
                client_avatar = client.profile.avatar
        except Exception:
            pass

        # Timezone-aware local formatting
        local_start = localtime(schedule.start_time)
        local_end = localtime(schedule.end_time)

        # e.g., "12 April"
        session_date = local_start.strftime('%d %B').lstrip('0')
        # e.g., "9:30AM - 10:00AM"
        start_str = local_start.strftime('%I:%M%p').lstrip('0')
        end_str = local_end.strftime('%I:%M%p').lstrip('0')
        session_time_window = f"{start_str} - {end_str}"

        duration_minutes = service.duration
        duration_formatted = f"{duration_minutes} Minutes"

        amount = payment.amount
        if amount == int(amount):
            amount_formatted = f"{int(amount)}$"
        else:
            amount_formatted = f"{amount}$"

        earnings_list.append({
            'client_name': client_name,
            'client_avatar': client_avatar,
            'session_date': session_date,
            'session_time_window': session_time_window,
            'duration_formatted': duration_formatted,
            'amount_formatted': amount_formatted,
            'amount': float(amount)
        })

    month_name = calendar.month_name[month]
    total_earnings = round(sum(item['amount'] for item in earnings_list), 2)
    total_sessions = len(earnings_list)

    return {
        'month': month,
        'month_name': month_name,
        'year': year,
        'total_earnings': float(total_earnings),
        'total_sessions': total_sessions,
        'earnings': earnings_list
    }


def toggle_coach_active_status(coach_profile: CoachProfile, action: Optional[str] = None) -> CoachProfile:
    """
    Deactivates or reactivates a coach profile.
    - If action is 'inactive' (or 'deactivate'): sets status to INACTIVE.
      Only approved coaches can be set to inactive.
    - If action is 'active' (or 'reactivate'): sets status back to APPROVED.
      Only inactive coaches can be reactivated.
    - If action is not supplied: toggles between APPROVED and INACTIVE.
    Raises ValidationError if coach is in an ineligible status (e.g. pending, rejected, blocked).
    """
    from rest_framework import serializers

    current_status = coach_profile.status.lower()

    if action:
        action_clean = action.strip().lower()
        if action_clean in ['inactive', 'deactivate']:
            target_status = CoachProfile.CoachStatus.INACTIVE
        elif action_clean in ['active', 'reactivate', 'approved']:
            target_status = CoachProfile.CoachStatus.APPROVED
        else:
            raise serializers.ValidationError({"detail": "Invalid action. Must be 'inactive' or 'active'."})
    else:
        # Toggle
        if current_status == CoachProfile.CoachStatus.APPROVED:
            target_status = CoachProfile.CoachStatus.INACTIVE
        elif current_status == CoachProfile.CoachStatus.INACTIVE:
            target_status = CoachProfile.CoachStatus.APPROVED
        else:
            raise serializers.ValidationError({
                "detail": f"Cannot toggle status when current status is '{coach_profile.status}'. Only approved or inactive coaches can toggle status."
            })

    if target_status == CoachProfile.CoachStatus.INACTIVE:
        if current_status != CoachProfile.CoachStatus.APPROVED:
            raise serializers.ValidationError({
                "detail": f"Only approved coaches can deactivate their profile. Current status is '{coach_profile.status}'."
            })
        coach_profile.status = CoachProfile.CoachStatus.INACTIVE
        coach_profile.save(update_fields=['status'])
    elif target_status == CoachProfile.CoachStatus.APPROVED:
        if current_status != CoachProfile.CoachStatus.INACTIVE:
            raise serializers.ValidationError({
                "detail": f"Only inactive coaches can reactivate their profile. Current status is '{coach_profile.status}'."
            })
        coach_profile.status = CoachProfile.CoachStatus.APPROVED
        coach_profile.save(update_fields=['status'])

    return coach_profile

