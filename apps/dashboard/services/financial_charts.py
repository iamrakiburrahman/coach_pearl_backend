"""
Financial chart data for the admin dashboard.

Aggregates the platform's revenue streams into a per-month time series that the
admin dashboard can plot directly.

Revenue streams exposed by the chart:

1. ``subscription``  - Subscription plan purchases (``Subscription`` + ``Plan.price``).
2. ``session``       - Paid coaching sessions (``ServicePayment``).
3. ``pay_per_minute``- Per-minute coaching call billing.
4. ``credit``        - Prepaid coaching credit top-ups.

Streams 3 and 4 have no backing ledger in the database yet, so they currently
return placeholder values. See the ``TODO`` markers in
``_get_pay_per_minute_total`` / ``_get_credit_total``.
"""
import calendar
from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple

from django.db.models import Sum
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.finance.models import ServicePayment, Subscription

CHART_FIELDS: Tuple[str, ...] = (
    'subscription',
    'pay_per_minute',
    'credit',
    'session',
)

# Number of months returned when no explicit range is provided.
DEFAULT_CHART_MONTHS = 6


def _resolve_month_range(
    start_year: Optional[int] = None,
    start_month: Optional[int] = None,
    end_year: Optional[int] = None,
    end_month: Optional[int] = None,
) -> Tuple[Tuple[int, int], Tuple[int, int]]:
    """
    Resolves and validates the requested month range.

    Defaults to the last 6 months ending on the current month (inclusive).

    Returns:
        A ``((start_year, start_month), (end_year, end_month))`` tuple.
    """
    now = timezone.now()
    current_year: int = now.year
    current_month: int = now.month

    if end_month is None:
        target_end_year: int = current_year if end_year is None else end_year
        target_end_month: int = current_month
    else:
        target_end_year = current_year if end_year is None else end_year
        target_end_month = end_month

    if not (1 <= target_end_month <= 12):
        raise ValidationError({"end_month": "End month must be between 1 and 12."})

    if start_month is None:
        if start_year is None:
            month = target_end_month - (DEFAULT_CHART_MONTHS - 1)
            year = target_end_year
            while month <= 0:
                month += 12
                year -= 1
            target_start_year, target_start_month = year, month
        else:
            target_start_year, target_start_month = start_year, 1
    else:
        target_start_year = target_end_year if start_year is None else start_year
        target_start_month = start_month

    if not (1 <= target_start_month <= 12):
        raise ValidationError({"start_month": "Start month must be between 1 and 12."})

    if (target_start_year, target_start_month) > (target_end_year, target_end_month):
        raise ValidationError({"detail": "Start date must be before or equal to end date."})

    return (target_start_year, target_start_month), (target_end_year, target_end_month)


def _build_months(
    start: Tuple[int, int],
    end: Tuple[int, int]
) -> List[Tuple[int, int]]:
    """
    Builds an inclusive, chronologically ordered list of ``(year, month)`` pairs.
    """
    months: List[Tuple[int, int]] = []
    year, month = start
    while (year, month) <= end:
        months.append((year, month))
        if month == 12:
            year, month = year + 1, 1
        else:
            month += 1
    return months


def _month_bounds(year: int, month: int) -> Tuple[datetime, datetime]:
    """
    Returns the timezone-aware start and end datetimes of the given month.
    """
    last_day = calendar.monthrange(year, month)[1]
    start_dt = timezone.make_aware(datetime(year, month, 1, 0, 0, 0))
    end_dt = timezone.make_aware(datetime(year, month, last_day, 23, 59, 59, 999999))
    return start_dt, end_dt


def _get_subscription_total(start_dt: datetime, end_dt: datetime) -> Decimal:
    """
    Total value of activated subscription plans within the month window.

    Uses ``Subscription.created_at`` as the purchase timestamp because the model
    has no dedicated ``paid_at`` column.
    """
    return Subscription.objects.filter(
        status=Subscription.SubscriptionStatus.ACTIVE,
        created_at__gte=start_dt,
        created_at__lte=end_dt,
    ).aggregate(total=Sum('plan__price'))['total'] or Decimal('0.00')


def _get_session_total(start_dt: datetime, end_dt: datetime) -> Decimal:
    """
    Total value of succeeded coaching session payments within the month window.
    """
    return ServicePayment.objects.filter(
        status=ServicePayment.ServicePaymentChoice.SUCCEEDED,
        paid_at__gte=start_dt,
        paid_at__lte=end_dt,
    ).aggregate(total=Sum('amount'))['total'] or Decimal('0.00')


def _get_pay_per_minute_total(start_dt: datetime, end_dt: datetime) -> Decimal:
    """
    Placeholder for the per-minute coaching call revenue.

    TODO: Replace with a real query once per-minute billing is implemented.
    No ledger currently records per-minute call charges - ``CoachProfile.per_minute_rate``
    only holds the rate, not the billed talk time. Introduce a talk-time/billing
    model (e.g. ``MinuteUsage`` with ``coach``, ``amount``, ``billed_at``) and
    aggregate its ``amount`` for the month window:
        MinuteUsage.objects.filter(
            billed_at__gte=start_dt, billed_at__lte=end_dt
        ).aggregate(total=Sum('amount'))['total']
    """
    return Decimal('0.00')


def _get_credit_total(start_dt: datetime, end_dt: datetime) -> Decimal:
    """
    Placeholder for prepaid coaching credit top-up revenue.

    TODO: Replace with a real query once a credit ledger exists.
    There is currently no credit purchase/top-up model and no user credit
    balance, so nothing can be aggregated here. Once the ledger lands, sum the
    top-up amounts for the month window:
        CreditPurchase.objects.filter(
            status='SUCCEEDED', created_at__gte=start_dt, created_at__lte=end_dt
        ).aggregate(total=Sum('amount'))['total']
    """
    return Decimal('0.00')


def _format_currency(value: float) -> str:
    """
    Formats a currency amount, dropping the decimals for whole values.
    """
    if value == int(value):
        return f"${int(value):,}"
    return f"${value:,.2f}"


def get_financial_chart_data(
    start_year: Optional[int] = None,
    start_month: Optional[int] = None,
    end_year: Optional[int] = None,
    end_month: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Returns the platform's financial chart series for an inclusive month range.

    Each of the four revenue streams (``subscription``, ``pay_per_minute``,
    ``credit``, ``session``) is reported for every month in the range, together
    with a summary block of totals, averages and peak values.

    ``pay_per_minute`` and ``credit`` are placeholder values until their
    respective ledgers are implemented - see the ``TODO`` markers in
    ``_get_pay_per_minute_total`` and ``_get_credit_total``.

    Args:
        start_year: First year of the range. Defaults to 6 months back.
        start_month: First month of the range. Defaults to 6 months back.
        end_year: Last year of the range. Defaults to the current year.
        end_month: Last month of the range. Defaults to the current month.

    Returns:
        A dict with ``data`` (one row per month), ``series`` (per-field arrays),
        ``summary`` (per-field totals/averages/peaks) and range metadata.
    """
    start, end = _resolve_month_range(start_year, start_month, end_year, end_month)
    months = _build_months(start, end)

    rows: List[Dict[str, Any]] = []
    series: Dict[str, List[float]] = {field: [] for field in CHART_FIELDS}
    totals: Dict[str, float] = {field: 0.0 for field in CHART_FIELDS}
    peaks: Dict[str, float] = {field: 0.0 for field in CHART_FIELDS}

    for year, month in months:
        start_dt, end_dt = _month_bounds(year, month)

        values = {
            'subscription': _get_subscription_total(start_dt, end_dt),
            'pay_per_minute': _get_pay_per_minute_total(start_dt, end_dt),
            'credit': _get_credit_total(start_dt, end_dt),
            'session': _get_session_total(start_dt, end_dt),
        }

        row: Dict[str, Any] = {
            'month': month,
            'year': year,
            'month_name': calendar.month_name[month],
            'iso_month': f"{year}-{month:02d}",
        }

        for field in CHART_FIELDS:
            amount = float(values[field])
            row[field] = amount
            row[f"{field}_display"] = _format_currency(amount)
            series[field].append(amount)
            totals[field] += amount
            peaks[field] = max(peaks[field], amount)

        grand_total = sum(float(values[field]) for field in CHART_FIELDS)
        row['total'] = grand_total
        row['total_display'] = _format_currency(grand_total)

        rows.append(row)

    month_count = len(months)
    summary: Dict[str, Any] = {
        'month_count': month_count,
        'currency': 'USD',
        'is_placeholder': True,
        'placeholder_fields': ['pay_per_minute', 'credit'],
    }

    for field in CHART_FIELDS:
        field_total = round(totals[field], 2)
        summary[field] = {
            'total': field_total,
            'total_display': _format_currency(field_total),
            'average': round(totals[field] / month_count, 2) if month_count else 0.0,
            'average_display': _format_currency(totals[field] / month_count) if month_count else '$0',
            'peak': round(peaks[field], 2),
            'peak_display': _format_currency(peaks[field]),
        }

    grand_summary_total = round(sum(totals.values()), 2)
    summary['grand_total'] = grand_summary_total
    summary['grand_total_display'] = _format_currency(grand_summary_total)

    return {
        'start_month': start[1],
        'start_year': start[0],
        'end_month': end[1],
        'end_year': end[0],
        'data': rows,
        'series': series,
        'summary': summary,
    }
