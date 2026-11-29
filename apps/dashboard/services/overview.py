import calendar
from datetime import datetime, date
from decimal import Decimal
from typing import Dict, Any, List, Optional
from django.db.models import Sum, Q
from django.utils import timezone

from apps.accounts.models import User
from apps.user.models import UserProfile
from apps.coaches.models import (
    CoachProfile,
    BookingSession,
    BiddingSession,
    BiddingSlot,
    CoachBid,
    BiddingLotteryTicket
)
from apps.finance.models import ServicePayment, Subscription
from apps.chat.models import ConversationMessage, Call
from apps.main.models import Report, SiteSetting
from apps.accounts.utils import build_absolute_avatar_url


def _format_time_ago(dt: Optional[datetime]) -> str:
    """Helper to format relative time ago string."""
    if not dt:
        return "recently"
    now = timezone.now()
    diff = now - dt
    total_seconds = int(diff.total_seconds())

    if total_seconds < 60:
        return "just now"
    elif total_seconds < 3600:
        mins = total_seconds // 60
        return f"{mins} min{'s' if mins > 1 else ''} ago"
    elif total_seconds < 86400:
        hours = total_seconds // 3600
        return f"{hours} hour{'s' if hours > 1 else ''} ago"
    elif total_seconds < 172800:
        return "yesterday"
    else:
        days = total_seconds // 86400
        return f"{days} days ago"


def get_dashboard_summary_cards() -> Dict[str, Any]:
    """
    Computes top 8 summary metric cards:
    Row 1:
      - total_users: Count of users with role='user'
      - active_coaches: Count of approved/active coaches
      - total_revenue: Total gross revenue from payments, subscriptions, and bidding ticket purchases
      - new_signups_today: Count of users registered today
    Row 2:
      - bookings_today: Count of sessions booked/scheduled today
      - instant_texts: Count of text chat messages
      - instant_calls: Count of audio/video calls
      - pending_reports: Count of unresolved user reports
    """
    now = timezone.now()
    today = now.date()

    # Total Users & Active Coaches
    total_users = User.objects.filter(role=User.Roles.USER).count()
    active_coaches = CoachProfile.objects.filter(
        status=CoachProfile.CoachStatus.APPROVED,
        user__is_active=True
    ).count()

    # Total Revenue Calculation
    service_rev = ServicePayment.objects.filter(
        status__in=[ServicePayment.ServicePaymentChoice.SUCCEEDED, 'SUCCESS']
    ).aggregate(total=Sum('amount'))['total'] or Decimal('0.00')

    subscription_rev = Subscription.objects.filter(
        status=Subscription.SubscriptionStatus.ACTIVE
    ).aggregate(total=Sum('plan__price'))['total'] or Decimal('0.00')

    # Total Bidding purchases
    from apps.coaches.models import BiddingTicketPurchase
    ticket_rev = BiddingTicketPurchase.objects.filter(
        status=BiddingTicketPurchase.PurchaseStatus.SUCCEEDED
    ).aggregate(total=Sum('total_amount'))['total'] or Decimal('0.00')

    total_revenue = service_rev + subscription_rev + ticket_rev

    # New signups today
    new_signups_today = User.objects.filter(
        role=User.Roles.USER,
        created_at__date=today
    ).count()

    # Bookings today
    bookings_today = BookingSession.objects.filter(
        Q(booked_at__date=today) | Q(schedule__start_time__date=today)
    ).count()

    # Instant Texts & Calls
    instant_texts = ConversationMessage.objects.filter(message_type='TEXT').count()
    instant_calls = Call.objects.count()

    # Pending Reports
    pending_reports = Report.objects.filter(status='PENDING').count()

    return {
        "total_users": total_users,
        "active_coaches": active_coaches,
        "total_revenue": float(total_revenue),
        "new_signups_today": new_signups_today,
        "bookings_today": bookings_today,
        "instant_texts": instant_texts,
        "instant_calls": instant_calls,
        "pending_reports": pending_reports,
    }


def get_dashboard_recent_activity(limit: int = 5) -> List[Dict[str, Any]]:
    """
    Retrieves recent activity items from subscriptions, bookings, reports, and calls.
    Returns structured list with user, action description, time ago, and avatar.
    """
    activities = []

    # 1. Recent Subscriptions
    recent_subs = Subscription.objects.select_related('user', 'plan').order_by('-created_at')[:limit]
    for sub in recent_subs:
        user_name = sub.user.username or (sub.user.email.split('@')[0] if sub.user.email else "User")
        try:
            profile = sub.user.profile
            if profile.full_name:
                user_name = profile.full_name
            avatar = profile.avatar
        except Exception:
            avatar = None

        plan_name = sub.plan.name if sub.plan else "Plan"
        activities.append({
            "id": f"sub_{sub.id}",
            "user_name": user_name,
            "user_avatar": build_absolute_avatar_url(avatar),
            "action": f"{user_name} purchased {plan_name} Plan",
            "type": "PURCHASE",
            "created_at": sub.created_at,
            "time_ago": _format_time_ago(sub.created_at)
        })

    # 2. Recent Bookings
    recent_bookings = BookingSession.objects.select_related(
        'user', 'coach', 'service'
    ).order_by('-booked_at')[:limit]
    for b in recent_bookings:
        user_name = b.user.username or (b.user.email.split('@')[0] if b.user.email else "User")
        try:
            profile = b.user.profile
            if profile.full_name:
                user_name = profile.full_name
            avatar = profile.avatar
        except Exception:
            avatar = None

        coach_name = b.coach.name or "Coach"
        activities.append({
            "id": f"booking_{b.id}",
            "user_name": user_name,
            "user_avatar": build_absolute_avatar_url(avatar),
            "action": f"{user_name} booked a session with Coach {coach_name}",
            "type": "BOOKING",
            "created_at": b.booked_at,
            "time_ago": _format_time_ago(b.booked_at)
        })

    # 3. Recent Reports
    recent_reports = Report.objects.select_related('reporter', 'reported_user').order_by('-created_at')[:limit]
    for r in recent_reports:
        user_name = r.reporter.username or (r.reporter.email.split('@')[0] if r.reporter.email else "User")
        try:
            profile = r.reporter.profile
            if profile.full_name:
                user_name = profile.full_name
            avatar = profile.avatar
        except Exception:
            avatar = None

        activities.append({
            "id": f"report_{r.id}",
            "user_name": user_name,
            "user_avatar": build_absolute_avatar_url(avatar),
            "action": f"User {user_name} flagged a message",
            "type": "REPORT",
            "created_at": r.created_at,
            "time_ago": _format_time_ago(r.created_at)
        })

    # 4. Recent Calls
    recent_calls = Call.objects.select_related('caller', 'receiver').order_by('-started_at')[:limit]
    for c in recent_calls:
        if not c.started_at:
            continue
        user_name = c.caller.username or (c.caller.email.split('@')[0] if c.caller.email else "User")
        try:
            profile = c.caller.profile
            if profile.full_name:
                user_name = profile.full_name
            avatar = profile.avatar
        except Exception:
            avatar = None

        action_desc = f"Missed call from user {user_name}" if c.status == 'MISSED' else f"Call with user {user_name}"
        activities.append({
            "id": f"call_{c.id}",
            "user_name": user_name,
            "user_avatar": build_absolute_avatar_url(avatar),
            "action": action_desc,
            "type": "CALL",
            "created_at": c.started_at,
            "time_ago": _format_time_ago(c.started_at)
        })

    # Sort all by created_at descending
    activities.sort(key=lambda x: x["created_at"], reverse=True)

    return activities[:limit]


def get_dashboard_featured_coaches_bidding() -> List[Dict[str, Any]]:
    """
    Retrieves the 5 featured coaches slots from the active bidding session or current winners.
    Slots 1 to 4: Competitive bidding slots with rank, coach name, winning bid amount.
    Slot 5: Lottery / Raffle draw slot with winner or ticket holder.
    """
    from apps.dashboard.services.bidding_management import ensure_bidding_cycle_up_to_date
    ensure_bidding_cycle_up_to_date()

    active_session = BiddingSession.objects.prefetch_related(
        'slots',
        'slots__bids',
        'slots__bids__coach',
        'slots__winning_coach',
        'slots__winning_ticket',
        'slots__winning_ticket__coach'
    ).filter(
        status__in=[BiddingSession.SessionStatus.ACTIVE, BiddingSession.SessionStatus.CLOSED]
    ).order_by('-created_at').first()

    slots_data = []

    if active_session:
        session_slots = {slot.slot_number: slot for slot in active_session.slots.all()}
        for slot_num in range(1, 6):
            slot = session_slots.get(slot_num)
            if not slot:
                continue

            if slot_num in [1, 2, 3, 4]:
                # Find highest active or winning bid
                top_bid = slot.bids.filter(
                    status__in=[CoachBid.BidStatus.ACTIVE, CoachBid.BidStatus.WON]
                ).order_by('-amount', 'updated_at').first()

                coach = slot.winning_coach or (top_bid.coach if top_bid else None)
                bid_amount = slot.winning_bid_amount or (top_bid.amount if top_bid else slot.minimum_price)

                coach_name = coach.name if coach else "Open Slot"
                coach_avatar = coach.avatar if coach else None
                coach_id = str(coach.id) if coach else None

                slots_data.append({
                    "rank": slot_num,
                    "slot_number": slot_num,
                    "type": "BIDDING",
                    "coach_id": coach_id,
                    "coach_name": coach_name,
                    "coach_avatar": build_absolute_avatar_url(coach_avatar),
                    "current_winning_bid": float(bid_amount),
                    "is_raffle_winner": False,
                    "display_text": f"#{slot_num} {coach_name} · Current Winning Bid: ${float(bid_amount):.0f}"
                })
            else:
                # Slot 5 is Lottery / Raffle
                winner_coach = slot.winning_coach
                if not winner_coach and slot.winning_ticket:
                    winner_coach = slot.winning_ticket.coach

                if not winner_coach:
                    winning_ticket = BiddingLotteryTicket.objects.filter(
                        bidding_session=active_session,
                        is_winner=True
                    ).select_related('coach').first()
                    if winning_ticket:
                        winner_coach = winning_ticket.coach

                coach_name = winner_coach.name if winner_coach else "Raffle Pending"
                coach_avatar = winner_coach.avatar if winner_coach else None
                coach_id = str(winner_coach.id) if winner_coach else None

                slots_data.append({
                    "rank": 5,
                    "slot_number": 5,
                    "type": "LOTTERY",
                    "coach_id": coach_id,
                    "coach_name": coach_name,
                    "coach_avatar": build_absolute_avatar_url(coach_avatar),
                    "current_winning_bid": float(slot.minimum_price),
                    "is_raffle_winner": bool(winner_coach),
                    "display_text": f"#5 {coach_name} · Raffle Draw Winner" if winner_coach else f"#5 Raffle Draw Pending (Ticket: ${float(slot.minimum_price):.0f})"
                })

    return slots_data


def get_dashboard_pending_coach_approvals(limit: int = 5) -> Dict[str, Any]:
    """
    Retrieves pending coach applications for admin approval card.
    """
    pending_qs = CoachProfile.objects.filter(
        status=CoachProfile.CoachStatus.PENDING
    ).select_related('user').order_by('-created_at')

    total_pending_count = pending_qs.count()
    coaches_list = []

    for coach in pending_qs[:limit]:
        specialty_str = coach.specialties[0] if coach.specialties and len(coach.specialties) > 0 else "Relationship Recovery"
        exp_str = f"{coach.years_of_experience} Years Exp." if coach.years_of_experience else (coach.expertise_level or "Certified Coach")
        subtitle = f"{specialty_str} · {exp_str}"

        coaches_list.append({
            "id": str(coach.id),
            "name": coach.name or (coach.user.email.split('@')[0] if coach.user else "Coach Applicant"),
            "email": coach.user.email if coach.user else None,
            "avatar": build_absolute_avatar_url(coach.avatar),
            "status": "Pending",
            "specialty": specialty_str,
            "experience": exp_str,
            "subtitle": subtitle,
            "created_at": coach.created_at
        })

    return {
        "total_pending_count": total_pending_count,
        "coaches": coaches_list
    }


def get_dashboard_revenue_overview() -> Dict[str, Any]:
    """
    Retrieves revenue overview chart data (monthly points) and current month breakdown.
    - chart_data: Monthly data points (e.g. Sep, Oct, Nov, Dec, Jan, Feb, March, April)
    - this_month:
      - monthly_revenue: Current month total revenue
      - platform_fees: Platform fee amount
      - platform_fee_percentage: Platform commission percentage
      - net_earnings: Net earnings
    """
    now = timezone.now()
    curr_year = now.year
    curr_month = now.month

    # Generate 8 months list (ending with current month)
    months = []
    m = curr_month
    y = curr_year
    for _ in range(8):
        months.append((y, m))
        m -= 1
        if m == 0:
            m = 12
            y -= 1
    months.reverse()

    chart_data = []
    has_any_revenue = False

    for y, m in months:
        last_day = calendar.monthrange(y, m)[1]
        start_dt = timezone.make_aware(datetime(y, m, 1, 0, 0, 0))
        end_dt = timezone.make_aware(datetime(y, m, last_day, 23, 59, 59, 999999))

        s_rev = ServicePayment.objects.filter(
            Q(status__iexact='SUCCEEDED') | Q(status__iexact='SUCCESS'),
            Q(paid_at__gte=start_dt, paid_at__lte=end_dt) |
            Q(paid_at__isnull=True, created_at__gte=start_dt, created_at__lte=end_dt)
        ).aggregate(total=Sum('amount'))['total'] or Decimal('0.00')

        sub_rev = Subscription.objects.filter(
            status=Subscription.SubscriptionStatus.ACTIVE,
            created_at__gte=start_dt,
            created_at__lte=end_dt
        ).aggregate(total=Sum('plan__price'))['total'] or Decimal('0.00')

        from apps.coaches.models import BiddingTicketPurchase
        t_rev = BiddingTicketPurchase.objects.filter(
            status__iexact='SUCCEEDED',
            created_at__gte=start_dt,
            created_at__lte=end_dt
        ).aggregate(total=Sum('total_amount'))['total'] or Decimal('0.00')

        month_total = s_rev + sub_rev + t_rev
        if month_total > 0:
            has_any_revenue = True

        month_abbr = calendar.month_abbr[m]
        chart_data.append({
            "month": month_abbr,
            "year": y,
            "revenue": float(month_total)
        })

    if not has_any_revenue:
        chart_data = []

    # Current month metrics
    start_of_current_month = timezone.make_aware(datetime(curr_year, curr_month, 1, 0, 0, 0))
    current_month_service_rev = ServicePayment.objects.filter(
        Q(status__iexact='SUCCEEDED') | Q(status__iexact='SUCCESS'),
        Q(paid_at__gte=start_of_current_month) |
        Q(paid_at__isnull=True, created_at__gte=start_of_current_month)
    ).aggregate(total=Sum('amount'))['total'] or Decimal('0.00')

    current_month_sub_rev = Subscription.objects.filter(
        status=Subscription.SubscriptionStatus.ACTIVE,
        created_at__gte=start_of_current_month
    ).aggregate(total=Sum('plan__price'))['total'] or Decimal('0.00')

    from apps.coaches.models import BiddingTicketPurchase
    current_month_ticket_rev = BiddingTicketPurchase.objects.filter(
        status__iexact='SUCCEEDED',
        created_at__gte=start_of_current_month
    ).aggregate(total=Sum('total_amount'))['total'] or Decimal('0.00')

    current_monthly_revenue = current_month_service_rev + current_month_sub_rev + current_month_ticket_rev

    site_setting = SiteSetting.get_settings()
    commission_rate = site_setting.session_commision if site_setting and site_setting.session_commision > 0 else Decimal('20.00')

    platform_fee_amount = (current_monthly_revenue * commission_rate) / Decimal('100.00')
    net_earnings = current_monthly_revenue - platform_fee_amount

    monthly_revenue_val = float(current_monthly_revenue)
    platform_fees_val = -float(platform_fee_amount) if platform_fee_amount > 0 else 0.0
    commission_rate_val = float(commission_rate)
    net_earnings_val = float(net_earnings)

    return {
        "chart_data": chart_data,
        "this_month": {
            "monthly_revenue": monthly_revenue_val,
            "platform_fees": platform_fees_val,
            "platform_fee_percentage": commission_rate_val,
            "net_earnings": net_earnings_val
        }
    }


def get_dashboard_overview_data() -> Dict[str, Any]:
    """
    Main aggregator returning all dashboard components:
    1. summary_cards (Row 1 + Row 2 KPI metrics)
    2. recent_activity
    3. featured_coaches_bidding
    4. coach_approval
    5. revenue_overview
    """
    summary_cards = get_dashboard_summary_cards()
    recent_activity = get_dashboard_recent_activity(limit=5)
    featured_coaches_bidding = get_dashboard_featured_coaches_bidding()
    coach_approval = get_dashboard_pending_coach_approvals(limit=5)
    revenue_overview = get_dashboard_revenue_overview()

    return {
        "summary_cards": summary_cards,
        "recent_activity": recent_activity,
        "featured_coaches_bidding": featured_coaches_bidding,
        "coach_approval": coach_approval,
        "revenue_overview": revenue_overview
    }
