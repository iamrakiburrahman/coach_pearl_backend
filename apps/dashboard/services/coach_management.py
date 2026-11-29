from decimal import Decimal
from django.db.models import (
    Q, Count, Sum, Avg, Subquery, OuterRef, IntegerField, DecimalField, Value, Case, When
)
from django.db.models.functions import Coalesce
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from django.shortcuts import get_object_or_404
from apps.coaches.models import CoachProfile, FeaturedCoach, BookingSession
from apps.finance.models import ServicePayment

def get_coach_list_data(search_query: str = None, status_filter: str = None):
    """
    Returns a queryset of CoachProfiles, select_related with user and annotated with
    completed sessions and earnings for the current month.
    Uses subqueries to avoid SQL Cartesian product when aggregating across both bookings and payments.
    """
    now = timezone.now()
    start_of_month = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

    sessions_subquery = Subquery(
        BookingSession.objects.filter(
            coach=OuterRef('pk'),
            status='COMPLETED',
            schedule__start_time__gte=start_of_month
        ).values('coach').annotate(cnt=Count('id')).values('cnt')[:1],
        output_field=IntegerField()
    )

    earnings_subquery = Subquery(
        ServicePayment.objects.filter(
            coach=OuterRef('pk'),
            status__in=['SUCCEEDED', 'SUCCESS'],
            paid_at__gte=start_of_month
        ).values('coach').annotate(
            total=Sum(
                Case(
                    When(net_amount__gt=0, then='net_amount'),
                    default='amount',
                    output_field=DecimalField(max_digits=12, decimal_places=2)
                )
            )
        ).values('total')[:1],
        output_field=DecimalField(max_digits=12, decimal_places=2)
    )

    queryset = CoachProfile.objects.select_related('user').annotate(
        current_month_sessions=Coalesce(sessions_subquery, Value(0)),
        current_month_earnings=Coalesce(
            earnings_subquery,
            Value(Decimal('0.00'), output_field=DecimalField(max_digits=12, decimal_places=2))
        )
    ).order_by('-created_at')

    # Apply search filter (name or email)
    if search_query:
        queryset = queryset.filter(
            Q(name__icontains=search_query) |
            Q(user__email__icontains=search_query)
        )

    # Apply status filter
    if status_filter:
        status_filter_lower = status_filter.lower()
        if status_filter_lower in CoachProfile.CoachStatus.values:
            queryset = queryset.filter(status=status_filter_lower)
        elif status_filter_lower != 'all':
            raise ValidationError({"status": f"Invalid status filter. Must be one of {CoachProfile.CoachStatus.values} or 'all'."})

    return queryset

def get_coach_profile_by_id_or_user_id(identifier: str) -> CoachProfile:
    """
    Looks up CoachProfile first by its primary key (CoachProfile.id).
    If not found, falls back to finding by user.id (CoachProfile.user_id).
    If neither matches, raises Http404.
    """
    from django.http import Http404
    try:
        coach_profile = CoachProfile.objects.select_related('user').filter(id=identifier).first()
        if not coach_profile:
            coach_profile = CoachProfile.objects.select_related('user').filter(user_id=identifier).first()
    except (ValueError, Exception):
        coach_profile = None

    if not coach_profile:
        raise Http404("No CoachProfile matches the given query.")
    return coach_profile


def update_coach_status(coach_profile_id: str, new_status: str, source: str = None) -> CoachProfile:
    """
    Updates the status of a CoachProfile.
    Looks up by CoachProfile ID first, falling back to User ID.
    If source == 'ai_reports', finds unresolved AI reports for that user and updates is_blocked or is_warned.
    """
    coach_profile = get_coach_profile_by_id_or_user_id(coach_profile_id)

    new_status_lower = new_status.lower()
    if new_status_lower not in CoachProfile.CoachStatus.values:
        raise ValidationError({"status": f"Invalid status. Must be one of {CoachProfile.CoachStatus.values}."})

    coach_profile.status = new_status_lower
    if new_status_lower == CoachProfile.CoachStatus.BLOCKED:
        coach_profile.verified = False
        coach_profile.save(update_fields=['status', 'verified'])
        coach_profile.user.is_active = False
        coach_profile.user.save(update_fields=['is_active'])
    elif new_status_lower == CoachProfile.CoachStatus.APPROVED:
        coach_profile.verified = True
        coach_profile.save(update_fields=['status', 'verified'])
        coach_profile.user.is_active = True
        coach_profile.user.save(update_fields=['is_active'])
    else:
        coach_profile.save(update_fields=['status'])

    # If source is ai_reports, update unresolved AI reports for this coach user
    if source and source.strip().lower() == 'ai_reports':
        from apps.ai.models import AIReport
        if new_status_lower == 'blocked':
            AIReport.objects.filter(user=coach_profile.user, is_resolved=False).update(is_blocked=True)
        elif new_status_lower in ['rejected', 'flagged']:
            AIReport.objects.filter(user=coach_profile.user, is_resolved=False).update(is_warned=True)

    return coach_profile


def get_coach_management_stats() -> dict:
    """
    Retrieves the following stats for coach management:
    - total_coaches: total number of coaches
    - pending_approval: number of coaches pending approval
    - featured_slots: number of featured coaches
    - average_rating: average rating of all coaches
    """
    total_coaches = CoachProfile.objects.count()
    pending_approval = CoachProfile.objects.filter(status=CoachProfile.CoachStatus.PENDING).count()
    featured_slots = FeaturedCoach.objects.count()

    avg_rating_data = CoachProfile.objects.aggregate(avg=Avg('rating'))
    average_rating = avg_rating_data['avg'] or 0.0

    return {
        "total_coaches": total_coaches,
        "pending_approval": pending_approval,
        "featured_slots": featured_slots,
        "average_rating": round(float(average_rating), 1)
    }

def get_coach_detail(coach_profile_id: str) -> CoachProfile:
    """
    Retrieves the CoachProfile detail for the dashboard.
    Looks up by CoachProfile ID first, falling back to User ID.
    """
    from django.http import Http404
    qs = CoachProfile.objects.select_related('user').prefetch_related(
        'certifications',
        'availabilities',
        'unavailabilities',
        'services'
    )
    try:
        coach_profile = qs.filter(id=coach_profile_id).first()
        if not coach_profile:
            coach_profile = qs.filter(user_id=coach_profile_id).first()
    except (ValueError, Exception):
        coach_profile = None

    if not coach_profile:
        raise Http404("No CoachProfile matches the given query.")
    return coach_profile

from django.core.mail import send_mail
from django.conf import settings

def reject_coach(coach_profile_id: str, reason: str) -> CoachProfile:
    """
    Rejects the CoachProfile application, updates its status to rejected,
    and sends a rejection email to the coach user with the provided reason.
    """
    coach_profile = get_coach_profile_by_id_or_user_id(coach_profile_id)
    
    if coach_profile.status == CoachProfile.CoachStatus.APPROVED:
        raise ValidationError({"detail": "Cannot reject a coach who is already approved."})
    elif coach_profile.status == CoachProfile.CoachStatus.REJECTED:
        raise ValidationError({"detail": "Cannot reject a coach who is already rejected."})

    coach_profile.status = CoachProfile.CoachStatus.REJECTED
    coach_profile.save(update_fields=['status'])

    # Send rejection email
    subject = "Coach Application Rejected"
    message = (
        f"Hello {coach_profile.name or 'Coach'},\n\n"
        f"We regret to inform you that your application to join Coach Pearl has been rejected for the following reason:\n\n"
        f"{reason}\n\n"
        f"Best regards,\nThe Coach Pearl Team"
    )
    
    try:
        send_mail(
            subject,
            message,
            settings.DEFAULT_FROM_EMAIL or 'noreply@coachpearl.com',
            [coach_profile.user.email],
            fail_silently=False,
        )
    except Exception as e:
        print(f"Rejection email sending failed: {str(e)}")

    return coach_profile


def approve_coach(coach_profile_id: str) -> CoachProfile:
    """
    Approves the CoachProfile application, updates its status to approved,
    and sends an approval email to the coach user.
    """
    coach_profile = get_coach_profile_by_id_or_user_id(coach_profile_id)
    
    if coach_profile.status == CoachProfile.CoachStatus.APPROVED:
        raise ValidationError({"detail": "Cannot approve a coach who is already approved."})
    
    if coach_profile.status == CoachProfile.CoachStatus.REJECTED:
        raise ValidationError({"detail": "Cannot approve a coach who is already rejected."})

    coach_profile.status = CoachProfile.CoachStatus.APPROVED
    coach_profile.verified = True
    coach_profile.save(update_fields=['status', 'verified'])
    coach_profile.user.is_active = True
    coach_profile.user.save(update_fields=['is_active'])

    # Send approval email
    subject = "Coach Application Approved"
    message = (
        f"Hello {coach_profile.name or 'Coach'},\n\n"
        f"We are pleased to inform you that your application to join Coach Pearl has been approved!\n\n"
        f"You can now log in to your account and set up your availability and services.\n\n"
        f"Best regards,\nThe Coach Pearl Team"
    )
    
    try:
        send_mail(
            subject,
            message,
            settings.DEFAULT_FROM_EMAIL or 'noreply@coachpearl.com',
            [coach_profile.user.email],
            fail_silently=False,
        )
    except Exception as e:
        print(f"Approval email sending failed: {str(e)}")

    return coach_profile


def get_coach_performance_list_data(
    search_query: str = None,
    plan_filter: str = None,
    ordering: str = None
):
    """
    Returns a queryset of CoachProfiles annotated with active subscription plan name,
    total completed session count, and total earnings.
    """
    from apps.finance.models import Subscription
    from decimal import Decimal
    from django.db.models import Subquery, OuterRef, DecimalField, Value
    from django.db.models.functions import Coalesce

    active_plan_subquery = Subquery(
        Subscription.objects.filter(
            user=OuterRef('user'),
            status=Subscription.SubscriptionStatus.ACTIVE
        ).order_by('-created_at').values('plan__name')[:1]
    )

    completed_sessions_subquery = Subquery(
        BookingSession.objects.filter(
            coach=OuterRef('pk'),
            status='COMPLETED'
        ).values('coach').annotate(cnt=Count('id')).values('cnt')[:1],
        output_field=IntegerField()
    )

    total_earnings_subquery = Subquery(
        ServicePayment.objects.filter(
            coach=OuterRef('pk'),
            status__in=['SUCCEEDED', 'SUCCESS']
        ).values('coach').annotate(
            total=Sum(
                Case(
                    When(net_amount__gt=0, then='net_amount'),
                    default='amount',
                    output_field=DecimalField(max_digits=12, decimal_places=2)
                )
            )
        ).values('total')[:1],
        output_field=DecimalField(max_digits=12, decimal_places=2)
    )

    queryset = CoachProfile.objects.select_related('user').annotate(
        active_plan_name=active_plan_subquery,
        completed_sessions_count=Coalesce(completed_sessions_subquery, Value(0)),
        total_earnings_sum=Coalesce(
            total_earnings_subquery,
            Value(Decimal('0.00'), output_field=DecimalField(max_digits=12, decimal_places=2))
        )
    )

    # Search filter (by coach name or user email)
    if search_query:
        search_query_clean = search_query.strip()
        queryset = queryset.filter(
            Q(name__icontains=search_query_clean) |
            Q(user__email__icontains=search_query_clean)
        )

    # Plan filter (e.g. Elite, Professional, Essential, Free)
    if plan_filter:
        plan_filter_clean = plan_filter.strip().lower()
        if plan_filter_clean in ['free', 'none']:
            queryset = queryset.filter(active_plan_name__isnull=True)
        else:
            queryset = queryset.filter(active_plan_name__iexact=plan_filter_clean)

    # Ordering
    valid_orderings = {
        'sessions': 'completed_sessions_count',
        '-sessions': '-completed_sessions_count',
        'earnings': 'total_earnings_sum',
        '-earnings': '-total_earnings_sum',
        'rating': 'rating',
        '-rating': '-rating',
        'name': 'name',
        '-name': '-name',
        'created_at': 'created_at',
        '-created_at': '-created_at',
    }

    if ordering and ordering in valid_orderings:
        queryset = queryset.order_by(valid_orderings[ordering])
    else:
        queryset = queryset.order_by('-created_at')

    return queryset




