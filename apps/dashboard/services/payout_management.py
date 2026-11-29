import uuid
from decimal import Decimal
from typing import Optional, Dict, Any
from django.db import transaction
from django.db.models import Q, Sum, Count
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime
from django.conf import settings
from rest_framework import serializers

from apps.coaches.models import (
    PayoutRequest,
    CoachWallet,
    WalletTransaction,
    CoachStripeAccount
)
from apps.coaches.services.stripe_connect import get_stripe_client


import datetime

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


def get_payout_summary_stats(
    coach_id: Optional[uuid.UUID] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None
) -> Dict[str, Any]:
    """
    Returns aggregate stats for all payout requests.
    """
    qs = PayoutRequest.objects.all()

    if coach_id:
        qs = qs.filter(Q(coach_id=coach_id) | Q(coach__user_id=coach_id))

    parsed_start = parse_date_or_datetime(start_date, is_end=False)
    if parsed_start:
        qs = qs.filter(requested_at__gte=parsed_start)

    parsed_end = parse_date_or_datetime(end_date, is_end=True)
    if parsed_end:
        qs = qs.filter(requested_at__lte=parsed_end)

    total_count = qs.count()
    pending_qs = qs.filter(status=PayoutRequest.PayoutStatus.PENDING)
    pending_count = pending_qs.count()
    pending_amount = pending_qs.aggregate(total=Sum('amount'))['total'] or Decimal('0.00')

    approved_qs = qs.filter(status=PayoutRequest.PayoutStatus.APPROVED)
    approved_count = approved_qs.count()
    approved_amount = approved_qs.aggregate(total=Sum('amount'))['total'] or Decimal('0.00')

    rejected_count = qs.filter(status=PayoutRequest.PayoutStatus.REJECTED).count()

    return {
        "total_count": total_count,
        "pending_count": pending_count,
        "pending_amount": f"{pending_amount:.2f}",
        "approved_count": approved_count,
        "approved_amount": f"{approved_amount:.2f}",
        "rejected_count": rejected_count
    }


def list_dashboard_payout_requests(
    status_filter: Optional[str] = None,
    coach_id: Optional[uuid.UUID] = None,
    search: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    ordering: Optional[str] = None
):
    """
    Returns filtered and sorted queryset of payout requests for admin dashboard.
    """
    queryset = PayoutRequest.objects.select_related(
        'coach',
        'coach__user',
        'coach__user__profile',
        'coach__stripe_account',
        'processed_by'
    ).all()

    if status_filter:
        queryset = queryset.filter(status__iexact=status_filter)

    if coach_id:
        queryset = queryset.filter(
            Q(coach_id=coach_id) |
            Q(coach__user_id=coach_id)
        )

    if search:
        queryset = queryset.filter(
            Q(coach__name__icontains=search) |
            Q(coach__user__email__icontains=search) |
            Q(coach__user__profile__full_name__icontains=search) |
            Q(stripe_transfer_id__icontains=search) |
            Q(coach__stripe_account__stripe_account_id__icontains=search)
        )

    parsed_start = parse_date_or_datetime(start_date, is_end=False)
    if parsed_start:
        queryset = queryset.filter(requested_at__gte=parsed_start)

    parsed_end = parse_date_or_datetime(end_date, is_end=True)
    if parsed_end:
        queryset = queryset.filter(requested_at__lte=parsed_end)

    valid_orderings = [
        'requested_at', '-requested_at',
        'amount', '-amount',
        'status', '-status'
    ]
    if ordering and ordering in valid_orderings:
        queryset = queryset.order_by(ordering)
    else:
        queryset = queryset.order_by('-requested_at')

    return queryset


def get_dashboard_payout_detail(payout_id: uuid.UUID) -> Dict[str, Any]:
    """
    Returns full details for a payout request including coach details,
    connected stripe account status, and wallet history.
    """
    payout_req = PayoutRequest.objects.select_related(
        'coach',
        'coach__user',
        'coach__user__profile',
        'coach__stripe_account',
        'coach__wallet',
        'processed_by'
    ).filter(id=payout_id).first()

    if not payout_req:
        raise serializers.ValidationError({"detail": "Payout request not found."})

    coach = payout_req.coach
    user = coach.user
    profile = getattr(user, 'profile', None)
    stripe_account = getattr(coach, 'stripe_account', None)
    wallet = getattr(coach, 'wallet', None)

    coach_name = coach.name or (profile.full_name if profile else "") or user.email

    transactions = []
    if wallet:
        tx_qs = WalletTransaction.objects.filter(wallet=wallet).order_by('-created_at')[:10]
        for tx in tx_qs:
            transactions.append({
                "id": str(tx.id),
                "transaction_type": tx.transaction_type,
                "gross_amount": f"{tx.gross_amount:.2f}",
                "commission_rate": f"{tx.commission_rate:.2f}%",
                "commission_amount": f"{tx.commission_amount:.2f}",
                "net_amount": f"{tx.amount:.2f}",
                "description": tx.description or "",
                "created_at": tx.created_at
            })

    return {
        "id": str(payout_req.id),
        "amount": f"{payout_req.amount:.2f}",
        "currency": payout_req.currency,
        "status": payout_req.status,
        "stripe_transfer_id": payout_req.stripe_transfer_id,
        "rejection_reason": payout_req.rejection_reason,
        "requested_at": payout_req.requested_at,
        "processed_at": payout_req.processed_at,
        "processed_by_email": payout_req.processed_by.email if payout_req.processed_by else None,
        "coach": {
            "id": str(coach.id),
            "user_id": str(user.id),
            "name": coach_name,
            "email": user.email,
            "rating": str(coach.rating),
            "verified": coach.verified,
        },
        "stripe_account": {
            "account_id": stripe_account.stripe_account_id if stripe_account else None,
            "status": stripe_account.status if stripe_account else None,
            "payouts_enabled": stripe_account.payouts_enabled if stripe_account else False,
            "charges_enabled": stripe_account.charges_enabled if stripe_account else False,
            "currency": stripe_account.currency if stripe_account else 'usd'
        } if stripe_account else None,
        "wallet": {
            "pending_balance": f"{wallet.pending_balance:.2f}" if wallet else "0.00",
            "withdrawable_balance": f"{wallet.withdrawable_balance:.2f}" if wallet else "0.00",
            "total_balance": f"{wallet.total_balance:.2f}" if wallet else "0.00",
        } if wallet else None,
        "recent_transactions": transactions
    }


def approve_payout_request(admin_user, payout_id: uuid.UUID) -> PayoutRequest:
    """
    Approves a PayoutRequest:
    1. Validates status is PENDING.
    2. Validates coach has active connected Stripe account with payouts_enabled.
    3. Initiates Stripe Transfer to coach's Stripe account.
    4. Marks PayoutRequest as APPROVED and updates WalletTransaction.
    """
    with transaction.atomic():
        payout_req = PayoutRequest.objects.select_for_update().filter(id=payout_id).first()
        if not payout_req:
            raise serializers.ValidationError({"detail": "Payout request not found."})

        if payout_req.status != PayoutRequest.PayoutStatus.PENDING:
            raise serializers.ValidationError({
                "detail": f"Cannot approve payout request with status {payout_req.status}."
            })

        coach = payout_req.coach
        stripe_account = getattr(coach, 'stripe_account', None)
        if not stripe_account or not stripe_account.payouts_enabled:
            raise serializers.ValidationError({
                "detail": "Coach does not have an active connected Stripe account with payouts enabled."
            })

        # Calculate amount in cents for Stripe Transfer
        amount_cents = int(payout_req.amount * 100)
        currency = payout_req.currency.lower()
        destination_account = stripe_account.stripe_account_id

        transfer_id = None
        stripe_client = get_stripe_client()

        try:
            transfer = stripe_client.Transfer.create(
                amount=amount_cents,
                currency=currency,
                destination=destination_account,
                description=f"Coach Pearl Payout for Request {payout_req.id}",
                metadata={
                    "payout_request_id": str(payout_req.id),
                    "coach_id": str(coach.id),
                    "user_email": coach.user.email
                }
            )
            transfer_id = transfer.id
        except Exception as e:
            if getattr(settings, 'STRIPE_SECRET_KEY', '').startswith(('sk_test_mock', 'mock')):
                transfer_id = f"tr_mock_{uuid.uuid4().hex[:16]}"
            else:
                raise serializers.ValidationError({"stripe_transfer_error": str(e)})

        payout_req.status = PayoutRequest.PayoutStatus.APPROVED
        payout_req.stripe_transfer_id = transfer_id
        payout_req.processed_at = timezone.now()
        payout_req.processed_by = admin_user
        payout_req.save()

        # Log final deduction transaction on wallet
        wallet = CoachWallet.objects.filter(coach=coach).first()
        if wallet:
            WalletTransaction.objects.create(
                wallet=wallet,
                payout_request=payout_req,
                transaction_type=WalletTransaction.TransactionType.PAYOUT_DEDUCTION,
                gross_amount=payout_req.amount,
                commission_rate=Decimal('0.00'),
                commission_amount=Decimal('0.00'),
                amount=-payout_req.amount,
                description=f"Payout approved (Transfer ID: {transfer_id})"
            )

        return payout_req


def reject_payout_request(admin_user, payout_id: uuid.UUID, rejection_reason: str = "") -> PayoutRequest:
    """
    Rejects a PayoutRequest:
    1. Validates status is PENDING.
    2. Refunds held amount back to CoachWallet.withdrawable_balance.
    3. Marks PayoutRequest as REJECTED.
    """
    with transaction.atomic():
        payout_req = PayoutRequest.objects.select_for_update().filter(id=payout_id).first()
        if not payout_req:
            raise serializers.ValidationError({"detail": "Payout request not found."})

        if payout_req.status != PayoutRequest.PayoutStatus.PENDING:
            raise serializers.ValidationError({
                "detail": f"Cannot reject payout request with status {payout_req.status}."
            })

        coach = payout_req.coach
        wallet = CoachWallet.objects.select_for_update().filter(coach=coach).first()
        if wallet:
            # Restore held funds to withdrawable_balance
            wallet.withdrawable_balance += payout_req.amount
            wallet.save(update_fields=['withdrawable_balance', 'updated_at'])

            WalletTransaction.objects.create(
                wallet=wallet,
                payout_request=payout_req,
                transaction_type=WalletTransaction.TransactionType.PAYOUT_REVERSAL,
                gross_amount=payout_req.amount,
                commission_rate=Decimal('0.00'),
                commission_amount=Decimal('0.00'),
                amount=payout_req.amount,
                description=f"Payout request rejected: {rejection_reason}" if rejection_reason else "Payout request rejected, funds restored."
            )

        payout_req.status = PayoutRequest.PayoutStatus.REJECTED
        payout_req.rejection_reason = rejection_reason
        payout_req.processed_at = timezone.now()
        payout_req.processed_by = admin_user
        payout_req.save()

        return payout_req
