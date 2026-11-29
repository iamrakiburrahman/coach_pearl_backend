from django.db.models import Count, Subquery, OuterRef, IntegerField, DecimalField, Value, Case, When
from apps.accounts.models import User
from apps.user.models import UserProfile, Onboarding
from apps.user.enums import EmotionalState
from apps.coaches.models import CoachProfile, BookingSession
from apps.finance.models import ServicePayment


def get_market_analytics_stats() -> dict:
    """
    Returns 4 market analytics stats:
    - total_users: count of registered users with role='user'
    - total_coaches: count of registered coaches with role='coach'
    - avg_session_per_user: average number of booking sessions per user (total sessions / total users)
    - percent_in_crisis_mode: percentage of users in crisis mode (crisis onboardings / total users * 100)
    """
    total_users = User.objects.filter(role=User.Roles.USER).count()
    total_coaches = User.objects.filter(role=User.Roles.COACH).count()

    total_sessions = BookingSession.objects.count()
    if total_users > 0:
        avg_session_per_user = round(total_sessions / total_users, 2)
    else:
        avg_session_per_user = 0.0

    crisis_count = Onboarding.objects.filter(
        user_profile__user__role=User.Roles.USER,
        emotional_state=EmotionalState.CRISIS
    ).count()

    if total_users > 0:
        percent_in_crisis_mode = round((crisis_count / total_users) * 100, 2)
    else:
        percent_in_crisis_mode = 0.0

    return {
        "total_users": total_users,
        "total_coaches": total_coaches,
        "avg_session_per_user": avg_session_per_user,
        "percent_in_crisis_mode": percent_in_crisis_mode,
    }


def get_market_analytics_user_data() -> dict:
    """
    Returns chart data for user market analytics:
    - age_groups: labels and counts for age group categories
    - genders: labels and counts for gender categories
    - emotional_states: labels and counts for emotional state categories
    """
    # 1. Age Group
    age_counts = dict(
        UserProfile.objects.filter(user__role=User.Roles.USER)
        .exclude(age_group__isnull=True)
        .exclude(age_group__exact='')
        .values('age_group')
        .annotate(count=Count('id'))
        .values_list('age_group', 'count')
    )
    age_groups_data = []
    for code, label in UserProfile.AgeGroups.choices:
        age_groups_data.append({
            "label": label,
            "count": age_counts.get(code, 0)
        })

    # 2. Gender
    gender_counts = dict(
        UserProfile.objects.filter(user__role=User.Roles.USER)
        .exclude(gender__isnull=True)
        .exclude(gender__exact='')
        .values('gender')
        .annotate(count=Count('id'))
        .values_list('gender', 'count')
    )
    genders_data = []
    for code, label in UserProfile.Genders.choices:
        genders_data.append({
            "label": label,
            "count": gender_counts.get(code, 0)
        })

    # 3. Emotional States
    emotional_counts = dict(
        Onboarding.objects.filter(user_profile__user__role=User.Roles.USER)
        .exclude(emotional_state__isnull=True)
        .exclude(emotional_state__exact='')
        .values('emotional_state')
        .annotate(count=Count('id'))
        .values_list('emotional_state', 'count')
    )
    emotional_states_data = []
    for code, label in EmotionalState.choices:
        emotional_states_data.append({
            "label": label,
            "count": emotional_counts.get(code, 0)
        })

    return {
        "age_groups": age_groups_data,
        "genders": genders_data,
        "emotional_states": emotional_states_data
    }


def get_market_analytics_coach_data() -> dict:
    """
    Returns coach locations breakdown:
    - Top 6 locations with location name, percentage, and count.
    - Other category aggregating remaining locations if any exist.
    """
    location_qs = (
        CoachProfile.objects.filter(user__role=User.Roles.COACH)
        .exclude(location__isnull=True)
        .exclude(location__exact='')
        .values('location')
        .annotate(count=Count('id'))
        .order_by('-count', 'location')
    )

    total_coaches_with_location = sum(item['count'] for item in location_qs)

    locations_data = []
    if total_coaches_with_location > 0:
        top_6 = list(location_qs[:6])
        remaining = list(location_qs[6:])

        for item in top_6:
            loc_name = item['location']
            count = item['count']
            pct = round((count / total_coaches_with_location) * 100, 2)
            locations_data.append({
                "location": loc_name,
                "percentage": pct,
                "count": count
            })

        other_count = sum(item['count'] for item in remaining)
        if other_count > 0:
            other_pct = round((other_count / total_coaches_with_location) * 100, 2)
            locations_data.append({
                "location": "Other",
                "percentage": other_pct,
                "count": other_count
            })

    return {
        "locations": locations_data
    }


def get_user_coach_growth_data(
    start_year: int = None,
    start_month: int = None,
    end_year: int = None,
    end_month: int = None,
    month_format: str = "name"
) -> dict:
    """
    Returns monthly user and coach registration growth metrics.
    Defaults to the last 6 months (inclusive of current month).
    """
    import calendar
    from datetime import datetime
    from django.utils import timezone
    from rest_framework.exceptions import ValidationError

    now = timezone.now()

    # Determine end month/year
    if end_year is None and end_month is None:
        target_end_year = now.year
        target_end_month = now.month
    elif end_year is not None and end_month is not None:
        target_end_year = end_year
        target_end_month = end_month
    elif end_year is not None:
        target_end_year = end_year
        target_end_month = now.month
    else:
        target_end_year = now.year
        target_end_month = end_month

    # Validate month range
    if not (1 <= target_end_month <= 12):
        raise ValidationError({"end_month": "End month must be between 1 and 12."})

    # Determine start month/year
    if start_year is None and start_month is None:
        # Default to 6 months including end month (go back 5 months)
        m = target_end_month - 5
        y = target_end_year
        while m <= 0:
            m += 12
            y -= 1
        target_start_year = y
        target_start_month = m
    elif start_year is not None and start_month is not None:
        target_start_year = start_year
        target_start_month = start_month
    elif start_year is not None:
        target_start_year = start_year
        target_start_month = 1
    else:
        target_start_year = target_end_year
        target_start_month = start_month

    if not (1 <= target_start_month <= 12):
        raise ValidationError({"start_month": "Start month must be between 1 and 12."})

    # Validate start is before or equal to end
    if (target_start_year, target_start_month) > (target_end_year, target_end_month):
        raise ValidationError({"detail": "Start date must be before or equal to end date."})

    # Build month list
    months = []
    curr_y, curr_m = target_start_year, target_start_month
    while (curr_y < target_end_year) or (curr_y == target_end_year and curr_m <= target_end_month):
        months.append((curr_y, curr_m))
        if curr_m == 12:
            curr_m = 1
            curr_y += 1
        else:
            curr_m += 1

    result = {}
    for y, m in months:
        # Construct timezone-aware bounds for the month
        last_day = calendar.monthrange(y, m)[1]
        start_dt = timezone.make_aware(datetime(y, m, 1, 0, 0, 0))
        end_dt = timezone.make_aware(datetime(y, m, last_day, 23, 59, 59, 999999))

        user_count = User.objects.filter(
            role=User.Roles.USER,
            created_at__gte=start_dt,
            created_at__lte=end_dt
        ).count()

        coach_count = User.objects.filter(
            role=User.Roles.COACH,
            created_at__gte=start_dt,
            created_at__lte=end_dt
        ).count()

        month_name = calendar.month_name[m]
        month_abbr = calendar.month_abbr[m]
        iso_month = f"{y}-{m:02d}"

        if month_format == "iso":
            key = iso_month
        elif month_format == "short":
            key = f"{month_abbr} {y}"
        else:
            key = f"{month_name} {y}"

        result[key] = {
            "user": user_count,
            "coach": coach_count,
            "users": user_count,
            "coaches": coach_count,
            "month": m,
            "year": y,
            "month_name": month_name,
            "iso_month": iso_month
        }

    return result


def get_revenue_trend_data(
    start_year: int = None,
    start_month: int = None,
    end_year: int = None,
    end_month: int = None,
    month_format: str = "name"
) -> dict:
    """
    Returns monthly revenue metrics for the platform.
    Defaults to the last 6 months (inclusive of current month).
    """
    import calendar
    from decimal import Decimal
    from datetime import datetime
    from django.db.models import Sum, Q
    from django.utils import timezone
    from rest_framework.exceptions import ValidationError
    from apps.finance.models import ServicePayment, Subscription
    from apps.coaches.models import BiddingTicketPurchase

    now = timezone.now()

    # Determine end month/year
    if end_year is None and end_month is None:
        target_end_year = now.year
        target_end_month = now.month
    elif end_year is not None and end_month is not None:
        target_end_year = end_year
        target_end_month = end_month
    elif end_year is not None:
        target_end_year = end_year
        target_end_month = now.month
    else:
        target_end_year = now.year
        target_end_month = end_month

    # Validate month range
    if not (1 <= target_end_month <= 12):
        raise ValidationError({"end_month": "End month must be between 1 and 12."})

    # Determine start month/year
    if start_year is None and start_month is None:
        # Default to 6 months including end month (go back 5 months)
        m = target_end_month - 5
        y = target_end_year
        while m <= 0:
            m += 12
            y -= 1
        target_start_year = y
        target_start_month = m
    elif start_year is not None and start_month is not None:
        target_start_year = start_year
        target_start_month = start_month
    elif start_year is not None:
        target_start_year = start_year
        target_start_month = 1
    else:
        target_start_year = target_end_year
        target_start_month = start_month

    if not (1 <= target_start_month <= 12):
        raise ValidationError({"start_month": "Start month must be between 1 and 12."})

    # Validate start is before or equal to end
    if (target_start_year, target_start_month) > (target_end_year, target_end_month):
        raise ValidationError({"detail": "Start date must be before or equal to end date."})

    # Build month list
    months = []
    curr_y, curr_m = target_start_year, target_start_month
    while (curr_y < target_end_year) or (curr_y == target_end_year and curr_m <= target_end_month):
        months.append((curr_y, curr_m))
        if curr_m == 12:
            curr_m = 1
            curr_y += 1
        else:
            curr_m += 1

    result = {}
    for y, m in months:
        last_day = calendar.monthrange(y, m)[1]
        start_dt = timezone.make_aware(datetime(y, m, 1, 0, 0, 0))
        end_dt = timezone.make_aware(datetime(y, m, last_day, 23, 59, 59, 999999))

        # 1. Service Payments
        service_revenue = ServicePayment.objects.filter(
            Q(status__iexact='SUCCEEDED') | Q(status__iexact='SUCCESS'),
            Q(paid_at__gte=start_dt, paid_at__lte=end_dt) |
            Q(paid_at__isnull=True, created_at__gte=start_dt, created_at__lte=end_dt)
        ).aggregate(total=Sum('amount'))['total'] or Decimal('0.00')

        # 2. Subscription Purchases
        subscription_revenue = Subscription.objects.filter(
            status=Subscription.SubscriptionStatus.ACTIVE,
            created_at__gte=start_dt,
            created_at__lte=end_dt
        ).aggregate(total=Sum('plan__price'))['total'] or Decimal('0.00')

        # 3. Bidding Ticket Purchases
        bidding_revenue = BiddingTicketPurchase.objects.filter(
            status__iexact='SUCCEEDED',
            created_at__gte=start_dt,
            created_at__lte=end_dt
        ).aggregate(total=Sum('total_amount'))['total'] or Decimal('0.00')

        total_rev = service_revenue + subscription_revenue + bidding_revenue
        total_float = float(total_rev)

        if total_float == int(total_float):
            revenue_display = f"${int(total_float):,}"
        else:
            revenue_display = f"${total_float:,.2f}"

        month_name = calendar.month_name[m]
        month_abbr = calendar.month_abbr[m]
        iso_month = f"{y}-{m:02d}"

        if month_format == "iso":
            key = iso_month
        elif month_format == "short":
            key = f"{month_abbr} {y}"
        else:
            key = f"{month_name} {y}"

        result[key] = {
            "revenue": total_float,
            "total_revenue": total_float,
            "revenue_display": revenue_display,
            "service_revenue": float(service_revenue),
            "subscription_revenue": float(subscription_revenue),
            "bidding_revenue": float(bidding_revenue),
            "month": m,
            "year": y,
            "month_name": month_name,
            "iso_month": iso_month
        }

    return result


def get_analytics_performance_stats() -> dict:
    """
    Returns platform analytics statistics:
    1. Last month metrics:
       - user_growth_percentage (month-over-month growth of users)
       - revenue_growth_percentage (month-over-month growth of revenue)
       - inactive_user_percentage (percentage of inactive users)
       - conversion_rate_percentage (percentage of users who made bookings/purchases)
       - active_user_count (MAU)
    2. Active users:
       - daily_active_users (DAU, last 24h)
       - weekly_active_users (WAU, last 7 days)
       - monthly_active_users (MAU, last 30 days)
    3. Top 3 Coaches:
       - Ordered by total earnings / completed sessions
       - Name, rating, sessions ("132 Sessions"), earnings ("$29,340.20"), rank ("1st", "2nd", "Third")
    """
    import calendar
    from decimal import Decimal
    from datetime import datetime, timedelta
    from django.db.models import Sum, Q, Count, DecimalField, Value
    from django.db.models.functions import Coalesce
    from django.utils import timezone
    from apps.accounts.models import User
    from apps.user.models import Onboarding, Timer
    from apps.coaches.models import CoachProfile, BookingSession, BiddingTicketPurchase
    from apps.finance.models import ServicePayment, Subscription
    from apps.chat.models import ConversationMessage, Call

    now = timezone.now()

    # 1. Date boundaries for current month and previous month
    curr_month_start = timezone.make_aware(datetime(now.year, now.month, 1, 0, 0, 0))
    curr_month_last_day = calendar.monthrange(now.year, now.month)[1]
    curr_month_end = timezone.make_aware(datetime(now.year, now.month, curr_month_last_day, 23, 59, 59, 999999))

    # Previous month
    if now.month == 1:
        prev_month = 12
        prev_year = now.year - 1
    else:
        prev_month = now.month - 1
        prev_year = now.year

    prev_month_start = timezone.make_aware(datetime(prev_year, prev_month, 1, 0, 0, 0))
    prev_month_last_day = calendar.monthrange(prev_year, prev_month)[1]
    prev_month_end = timezone.make_aware(datetime(prev_year, prev_month, prev_month_last_day, 23, 59, 59, 999999))

    # 2. User Growth Percentage (MoM)
    curr_users = User.objects.filter(role=User.Roles.USER, created_at__gte=curr_month_start, created_at__lte=curr_month_end).count()
    prev_users = User.objects.filter(role=User.Roles.USER, created_at__gte=prev_month_start, created_at__lte=prev_month_end).count()

    if prev_users > 0:
        user_growth_pct = round(((curr_users - prev_users) / prev_users) * 100, 2)
    elif curr_users > 0:
        user_growth_pct = 100.0
    else:
        user_growth_pct = 0.0

    # 3. Revenue Growth Percentage (MoM)
    def calc_rev(s_dt, e_dt):
        serv_rev = ServicePayment.objects.filter(
            Q(status__iexact='SUCCEEDED') | Q(status__iexact='SUCCESS'),
            Q(paid_at__gte=s_dt, paid_at__lte=e_dt) |
            Q(paid_at__isnull=True, created_at__gte=s_dt, created_at__lte=e_dt)
        ).aggregate(total=Sum('amount'))['total'] or Decimal('0.00')

        sub_rev = Subscription.objects.filter(
            status=Subscription.SubscriptionStatus.ACTIVE,
            created_at__gte=s_dt,
            created_at__lte=e_dt
        ).aggregate(total=Sum('plan__price'))['total'] or Decimal('0.00')

        bid_rev = BiddingTicketPurchase.objects.filter(
            status__iexact='SUCCEEDED',
            created_at__gte=s_dt,
            created_at__lte=e_dt
        ).aggregate(total=Sum('total_amount'))['total'] or Decimal('0.00')

        return float(serv_rev + sub_rev + bid_rev)

    curr_rev = calc_rev(curr_month_start, curr_month_end)
    prev_rev = calc_rev(prev_month_start, prev_month_end)

    if prev_rev > 0:
        revenue_growth_pct = round(((curr_rev - prev_rev) / prev_rev) * 100, 2)
    elif curr_rev > 0:
        revenue_growth_pct = 100.0
    else:
        revenue_growth_pct = 0.0

    # 4. Inactive User Percentage
    total_users_count = User.objects.filter(role=User.Roles.USER).count()
    thirty_days_ago = now - timedelta(days=30)
    seven_days_ago = now - timedelta(days=7)
    one_day_ago = now - timedelta(days=1)

    inactive_users_count = User.objects.filter(role=User.Roles.USER).filter(
        Q(is_active=False) |
        (Q(last_login__lt=thirty_days_ago) & Q(created_at__lt=thirty_days_ago)) |
        (Q(last_login__isnull=True) & Q(created_at__lt=thirty_days_ago))
    ).count()

    if total_users_count > 0:
        inactive_user_pct = round((inactive_users_count / total_users_count) * 100, 2)
    else:
        inactive_user_pct = 0.0

    # 5. Conversion Tracking Funnel
    # signups: total registered users with role='user'
    signups = total_users_count

    # onboardings: count of users who have an onboarding record
    onboardings = User.objects.filter(
        role=User.Roles.USER,
        profile__onboarding__isnull=False
    ).distinct().count()

    # started_no_contact_timer: count of users who started at least one timer
    started_no_contact_timer = User.objects.filter(
        role=User.Roles.USER,
        profile__timers__isnull=False
    ).distinct().count()

    # contacted_coach: count of users who have contacted a coach (booking, message, or call)
    coach_user_ids = list(User.objects.filter(role=User.Roles.COACH).values_list('id', flat=True))
    contacted_coach = User.objects.filter(role=User.Roles.USER).filter(
        Q(bookings__isnull=False) |
        Q(sent_messages__conversation__participants__user_id__in=coach_user_ids) |
        Q(initiated_calls__receiver_id__in=coach_user_ids) |
        Q(received_calls__caller_id__in=coach_user_ids)
    ).distinct().count()

    # Conversion Rate Percentage
    converted_users_count = User.objects.filter(role=User.Roles.USER).filter(
        Q(bookings__isnull=False) |
        Q(service_payments__isnull=False) |
        Q(subscriptions__isnull=False)
    ).distinct().count()

    if total_users_count > 0:
        conversion_rate_pct = round((converted_users_count / total_users_count) * 100, 2)
    else:
        conversion_rate_pct = 0.0

    # 6. Active Users (DAU, WAU, MAU)
    dau = User.objects.filter(role=User.Roles.USER, is_active=True).filter(
        Q(last_login__gte=one_day_ago) | Q(created_at__gte=one_day_ago) | Q(updated_at__gte=one_day_ago)
    ).distinct().count()

    wau = User.objects.filter(role=User.Roles.USER, is_active=True).filter(
        Q(last_login__gte=seven_days_ago) | Q(created_at__gte=seven_days_ago) | Q(updated_at__gte=seven_days_ago)
    ).distinct().count()

    mau = User.objects.filter(role=User.Roles.USER, is_active=True).filter(
        Q(last_login__gte=thirty_days_ago) | Q(created_at__gte=thirty_days_ago) | Q(updated_at__gte=thirty_days_ago)
    ).distinct().count()

    # 7. Top 3 Coaches
    rank_display_map = {1: "1st", 2: "2nd", 3: "Third"}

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

    coaches_qs = CoachProfile.objects.select_related('user').annotate(
        completed_sessions=Coalesce(completed_sessions_subquery, Value(0)),
        total_earnings=Coalesce(
            total_earnings_subquery,
            Value(Decimal('0.00'), output_field=DecimalField(max_digits=12, decimal_places=2))
        )
    ).order_by('-total_earnings', '-completed_sessions', '-rating', 'name')[:3]

    top_coaches_list = []
    for rank, coach in enumerate(coaches_qs, start=1):
        earnings_val = float(coach.total_earnings or 0.0)
        sessions_cnt = int(coach.completed_sessions or 0)
        sess_text = "Session" if sessions_cnt == 1 else "Sessions"

        if earnings_val == int(earnings_val):
            earnings_str = f"${int(earnings_val):,}"
        else:
            earnings_str = f"${earnings_val:,.2f}"

        avatar_url = None
        if coach.avatar:
            if hasattr(coach.avatar, 'url'):
                avatar_url = coach.avatar.url
            else:
                avatar_url = str(coach.avatar)

        top_coaches_list.append({
            "id": str(coach.id),
            "name": coach.name or (coach.user.email if coach.user else "Coach"),
            "avatar": avatar_url,
            "rating": round(float(coach.rating or 0.0), 1),
            "sessions": sessions_cnt,
            "sessions_display": f"{sessions_cnt} {sess_text}",
            "earnings": earnings_val,
            "earnings_display": earnings_str,
            "rank": rank,
            "rank_display": rank_display_map.get(rank, f"{rank}th")
        })

    return {
        "last_month": {
            "user_growth_percentage": user_growth_pct,
            "revenue_growth_percentage": revenue_growth_pct,
            "inactive_user_percentage": inactive_user_pct,
            "conversion_rate_percentage": conversion_rate_pct,
            "active_user_count": mau
        },
        "user_growth_percentage": user_growth_pct,
        "revenue_growth_percentage": revenue_growth_pct,
        "inactive_user_percentage": inactive_user_pct,
        "conversion_rate_percentage": conversion_rate_pct,
        "active_users": {
            "daily": dau,
            "weekly": wau,
            "monthly": mau
        },
        "daily_active_users": dau,
        "weekly_active_users": wau,
        "monthly_active_users": mau,
        "top_coaches": top_coaches_list,
        "total_users": total_users_count,
        "signups": signups,
        "onboardings": onboardings,
        "started_no_contact_timer": started_no_contact_timer,
        "contacted_coach": contacted_coach
    }



