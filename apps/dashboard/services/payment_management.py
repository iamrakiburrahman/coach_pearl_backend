import uuid
import datetime
from decimal import Decimal
from typing import Optional, Dict, Any
from django.db.models import Q, Sum, Count, QuerySet
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime

from apps.finance.models import ServicePayment


def parse_date_or_datetime(val: Optional[str], is_end: bool = False) -> Optional[datetime.datetime]:
    if not val:
        return None
    val = val.strip()
    if 'T' in val or ' ' in val:
        parsed_dt = parse_datetime(val)
        if parsed_dt:
            return timezone.make_aware(parsed_dt) if timezone.is_naive(parsed_dt) else parsed_dt

    parsed_d = parse_date(val)
    if parsed_d:
        if is_end:
            dt = datetime.datetime.combine(parsed_d, datetime.time.max)
        else:
            dt = datetime.datetime.combine(parsed_d, datetime.time.min)
        return timezone.make_aware(dt) if timezone.is_naive(dt) else dt

    parsed_dt = parse_datetime(val)
    if parsed_dt:
        return timezone.make_aware(parsed_dt) if timezone.is_naive(parsed_dt) else parsed_dt
    return None


def get_dashboard_payment_summary_stats(
    coach_id: Optional[uuid.UUID] = None,
    user_id: Optional[uuid.UUID] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None
) -> Dict[str, Any]:
    """
    Returns aggregate summary statistics for service payments.
    """
    qs = ServicePayment.objects.all()

    if coach_id:
        qs = qs.filter(Q(coach_id=coach_id) | Q(coach__user_id=coach_id))
    if user_id:
        qs = qs.filter(user_id=user_id)

    parsed_start = parse_date_or_datetime(start_date, is_end=False)
    if parsed_start:
        qs = qs.filter(
            Q(paid_at__gte=parsed_start) |
            Q(paid_at__isnull=True, created_at__gte=parsed_start)
        )

    parsed_end = parse_date_or_datetime(end_date, is_end=True)
    if parsed_end:
        qs = qs.filter(
            Q(paid_at__lte=parsed_end) |
            Q(paid_at__isnull=True, created_at__lte=parsed_end)
        )

    total_count = qs.count()
    total_amount = qs.aggregate(total=Sum('amount'))['total'] or Decimal('0.00')
    total_platform_fee = qs.aggregate(total=Sum('platform_fee'))['total'] or Decimal('0.00')
    total_net_amount = qs.aggregate(total=Sum('net_amount'))['total'] or Decimal('0.00')

    succeeded_qs = qs.filter(status__iexact='SUCCEEDED')
    succeeded_count = succeeded_qs.count()
    succeeded_amount = succeeded_qs.aggregate(total=Sum('amount'))['total'] or Decimal('0.00')
    succeeded_platform_fee = succeeded_qs.aggregate(total=Sum('platform_fee'))['total'] or Decimal('0.00')
    succeeded_net_amount = succeeded_qs.aggregate(total=Sum('net_amount'))['total'] or Decimal('0.00')

    pending_qs = qs.filter(status__iexact='PENDING')
    pending_count = pending_qs.count()
    pending_amount = pending_qs.aggregate(total=Sum('amount'))['total'] or Decimal('0.00')

    failed_qs = qs.filter(status__iexact='FAILED')
    failed_count = failed_qs.count()
    failed_amount = failed_qs.aggregate(total=Sum('amount'))['total'] or Decimal('0.00')

    return {
        "total_count": total_count,
        "total_amount": f"{total_amount:.2f}",
        "total_platform_fee": f"{total_platform_fee:.2f}",
        "total_net_amount": f"{total_net_amount:.2f}",
        "succeeded_count": succeeded_count,
        "succeeded_amount": f"{succeeded_amount:.2f}",
        "succeeded_platform_fee": f"{succeeded_platform_fee:.2f}",
        "succeeded_net_amount": f"{succeeded_net_amount:.2f}",
        "pending_count": pending_count,
        "pending_amount": f"{pending_amount:.2f}",
        "failed_count": failed_count,
        "failed_amount": f"{failed_amount:.2f}"
    }


def list_dashboard_payments(
    status_filter: Optional[str] = None,
    coach_id: Optional[uuid.UUID] = None,
    user_id: Optional[uuid.UUID] = None,
    payment_method: Optional[str] = None,
    search: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    ordering: Optional[str] = None
) -> QuerySet[ServicePayment]:
    """
    Returns a filtered and sorted queryset of ServicePayments for the admin dashboard.
    """
    queryset = ServicePayment.objects.select_related(
        'user',
        'user__profile',
        'coach',
        'coach__user',
        'coach__user__profile',
        'booking',
        'booking__service',
        'booking__schedule'
    ).all()

    if status_filter:
        queryset = queryset.filter(status__iexact=status_filter)

    if coach_id:
        queryset = queryset.filter(
            Q(coach_id=coach_id) |
            Q(coach__user_id=coach_id)
        )

    if user_id:
        queryset = queryset.filter(user_id=user_id)

    if payment_method:
        queryset = queryset.filter(payment_method__iexact=payment_method)

    if search:
        queryset = queryset.filter(
            Q(user__email__icontains=search) |
            Q(user__profile__full_name__icontains=search) |
            Q(coach__name__icontains=search) |
            Q(coach__user__email__icontains=search) |
            Q(coach__user__profile__full_name__icontains=search) |
            Q(transaction_id__icontains=search) |
            Q(booking__service__title__icontains=search)
        )

    parsed_start = parse_date_or_datetime(start_date, is_end=False)
    if parsed_start:
        queryset = queryset.filter(
            Q(paid_at__gte=parsed_start) |
            Q(paid_at__isnull=True, created_at__gte=parsed_start)
        )

    parsed_end = parse_date_or_datetime(end_date, is_end=True)
    if parsed_end:
        queryset = queryset.filter(
            Q(paid_at__lte=parsed_end) |
            Q(paid_at__isnull=True, created_at__lte=parsed_end)
        )

    valid_orderings = [
        'paid_at', '-paid_at',
        'created_at', '-created_at',
        'amount', '-amount',
        'status', '-status'
    ]
    if ordering and ordering in valid_orderings:
        queryset = queryset.order_by(ordering)
    else:
        # Default order by -paid_at, fallback to -created_at
        queryset = queryset.order_by('-paid_at', '-created_at', '-id')

    return queryset


def update_payment_status(payment_id: uuid.UUID | str, new_status: str) -> ServicePayment:
    """
    Updates the status of a ServicePayment record from the admin dashboard.
    If transitioning to SUCCEEDED: sets paid_at, confirms booking session, and credits pending coach earning.
    If transitioning to FAILED, CANCELED, or CANCELED_BY_STRIPE: marks booking session as CANCELLED.
    If transitioning to PENDING: marks booking session as PENDING.
    """
    from django.shortcuts import get_object_or_404
    payment = get_object_or_404(
        ServicePayment.objects.select_related(
            'user',
            'user__profile',
            'coach',
            'coach__user',
            'coach__user__profile',
            'booking',
            'booking__service',
            'booking__schedule'
        ),
        id=payment_id
    )

    status_upper = new_status.strip().upper()
    payment.status = status_upper

    if status_upper == ServicePayment.ServicePaymentChoice.SUCCEEDED:
        if not payment.paid_at:
            payment.paid_at = timezone.now()
        if payment.booking:
            payment.booking.status = 'CONFIRMED'
            payment.booking.save(update_fields=['status'])
            from apps.coaches.services.wallet import credit_pending_booking_earning
            credit_pending_booking_earning(booking=payment.booking, payment=payment)
    elif status_upper in [
        ServicePayment.ServicePaymentChoice.FAILED,
        ServicePayment.ServicePaymentChoice.CANCELED,
        ServicePayment.ServicePaymentChoice.CANCELED_BY_STRIPE
    ]:
        if payment.booking:
            payment.booking.status = 'CANCELLED'
            payment.booking.save(update_fields=['status'])
    elif status_upper == ServicePayment.ServicePaymentChoice.PENDING:
        if payment.booking:
            payment.booking.status = 'PENDING'
            payment.booking.save(update_fields=['status'])

    payment.save()
    return payment


def get_financial_stats() -> Dict[str, Any]:
    """
    Retrieves high-level platform financial statistics:
    1. total_payment_today: Total payments completed today across service bookings and tickets.
    2. platform_earnings_today: Total platform fees/earnings captured today.
    3. total_pending_payouts_amount: Total amount of coach payout requests currently pending approval.
    4. open_disputes_count: Total count of open disputes (dummy data until disputes system is implemented).
    """
    today = timezone.now().date()

    # 1. Total service payments today (SUCCEEDED)
    service_payments_today = ServicePayment.objects.filter(
        status__iexact=ServicePayment.ServicePaymentChoice.SUCCEEDED
    ).filter(
        Q(paid_at__date=today) | Q(paid_at__isnull=True, created_at__date=today)
    )

    service_amount_today = service_payments_today.aggregate(total=Sum('amount'))['total'] or Decimal('0.00')
    service_platform_fee_today = service_payments_today.aggregate(total=Sum('platform_fee'))['total'] or Decimal('0.00')

    # Bidding ticket purchases today (if any)
    ticket_purchases_amount = Decimal('0.00')
    try:
        from apps.coaches.models import BiddingTicketPurchase
        ticket_purchases_amount = BiddingTicketPurchase.objects.filter(
            status=BiddingTicketPurchase.PurchaseStatus.SUCCEEDED,
            created_at__date=today
        ).aggregate(total=Sum('total_amount'))['total'] or Decimal('0.00')
    except Exception:
        pass

    total_payment_today = service_amount_today + ticket_purchases_amount
    platform_earnings_today = service_platform_fee_today + ticket_purchases_amount

    # 2. Total pending payouts amount
    total_pending_payouts_amount = Decimal('0.00')
    try:
        from apps.coaches.models import PayoutRequest
        pending_qs = PayoutRequest.objects.filter(status=PayoutRequest.PayoutStatus.PENDING)
        total_pending_payouts_amount = pending_qs.aggregate(total=Sum('amount'))['total'] or Decimal('0.00')
    except Exception:
        pass

    # 3. Open disputes count
    # TODO: Open disputes model and Stripe dispute sync are not currently implemented.
    # When a Dispute model or Stripe dispute webhook handler is added, replace this dummy value
    # with the actual query (e.g. Dispute.objects.filter(status='OPEN').count()).
    open_disputes_count = 0

    return {
        "total_payment_today": total_payment_today,
        "platform_earnings_today": platform_earnings_today,
        "total_pending_payouts_amount": total_pending_payouts_amount,
        "open_disputes_count": open_disputes_count,
    }

