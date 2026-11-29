import uuid
import datetime
from decimal import Decimal
from typing import Optional, Dict, Any
from django.db.models import Q, Sum, Count, QuerySet
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime

from apps.coaches.models import WalletTransaction, CoachWallet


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


def get_dashboard_transaction_summary_stats(
    wallet_id: Optional[uuid.UUID] = None,
    coach_id: Optional[uuid.UUID] = None
) -> Dict[str, Any]:
    """
    Returns aggregate summary statistics for wallet transactions.
    """
    qs = WalletTransaction.objects.all()

    if wallet_id:
        qs = qs.filter(wallet_id=wallet_id)
    if coach_id:
        qs = qs.filter(wallet__coach_id=coach_id)

    total_count = qs.count()
    gross_sum = qs.aggregate(total=Sum('gross_amount'))['total'] or Decimal('0.00')
    commission_sum = qs.aggregate(total=Sum('commission_amount'))['total'] or Decimal('0.00')
    net_sum = qs.aggregate(total=Sum('amount'))['total'] or Decimal('0.00')

    # Positive credits vs negative deductions
    credits_sum = qs.filter(amount__gt=0).aggregate(total=Sum('amount'))['total'] or Decimal('0.00')
    debits_sum = qs.filter(amount__lt=0).aggregate(total=Sum('amount'))['total'] or Decimal('0.00')

    # Breakdown by transaction type
    type_counts = {}
    for item in qs.values('transaction_type').annotate(count=Count('id'), total_amount=Sum('amount')):
        type_counts[item['transaction_type']] = {
            "count": item['count'],
            "total_amount": f"{item['total_amount']:.2f}"
        }

    return {
        "total_count": total_count,
        "total_gross_amount": f"{gross_sum:.2f}",
        "total_commission_amount": f"{commission_sum:.2f}",
        "total_net_amount": f"{net_sum:.2f}",
        "total_credits_amount": f"{credits_sum:.2f}",
        "total_debits_amount": f"{abs(debits_sum):.2f}",
        "breakdown_by_type": type_counts
    }


def list_dashboard_transactions(
    transaction_type: Optional[str] = None,
    coach_id: Optional[uuid.UUID] = None,
    search: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    ordering: Optional[str] = None
) -> QuerySet[WalletTransaction]:
    """
    Returns a filtered and sorted queryset of WalletTransactions for the admin dashboard.
    """
    queryset = WalletTransaction.objects.select_related(
        'wallet',
        'wallet__coach',
        'wallet__coach__user',
        'wallet__coach__user__profile',
        'booking',
        'booking__service',
        'booking__user',
        'booking__user__profile',
        'payout_request'
    ).all()

    if transaction_type:
        queryset = queryset.filter(transaction_type__iexact=transaction_type)

    if coach_id:
        queryset = queryset.filter(
            Q(wallet__coach_id=coach_id) |
            Q(wallet__coach__user_id=coach_id)
        )

    if search:
        queryset = queryset.filter(
            Q(wallet__coach__name__icontains=search) |
            Q(wallet__coach__user__email__icontains=search) |
            Q(wallet__coach__user__profile__full_name__icontains=search) |
            Q(description__icontains=search) |
            Q(booking__service__title__icontains=search) |
            Q(payout_request__stripe_transfer_id__icontains=search)
        )

    parsed_start = parse_date_or_datetime(start_date, is_end=False)
    if parsed_start:
        queryset = queryset.filter(created_at__gte=parsed_start)

    parsed_end = parse_date_or_datetime(end_date, is_end=True)
    if parsed_end:
        queryset = queryset.filter(created_at__lte=parsed_end)

    valid_orderings = [
        'created_at', '-created_at',
        'amount', '-amount',
        'gross_amount', '-gross_amount',
        'commission_amount', '-commission_amount'
    ]
    if ordering and ordering in valid_orderings:
        queryset = queryset.order_by(ordering)
    else:
        queryset = queryset.order_by('-created_at')

    return queryset
