import uuid
from decimal import Decimal
from typing import Optional, Dict, Any
from django.db import transaction
from django.utils import timezone
from rest_framework import serializers

from apps.coaches.models import (
    CoachProfile,
    CoachWallet,
    PayoutRequest,
    WalletTransaction,
    BookingSession,
    CoachStripeAccount
)
from apps.main.models import SiteSetting


def get_or_create_coach_wallet(coach_profile: CoachProfile) -> CoachWallet:
    """
    Retrieves or safely creates a CoachWallet instance for the given CoachProfile.
    """
    wallet, _ = CoachWallet.objects.get_or_create(coach=coach_profile)
    return wallet


def get_coach_wallet_overview(coach_profile: CoachProfile) -> Dict[str, Any]:
    """
    Returns an overview of the coach wallet including:
    - pending_balance
    - withdrawable_balance
    - total_balance
    - currency
    - stripe_payouts_enabled (boolean indicating if coach can withdraw)
    - recent_transactions
    - recent_payout_requests
    """
    wallet = get_or_create_coach_wallet(coach_profile)
    
    stripe_account = getattr(coach_profile, 'stripe_account', None)
    stripe_ready = bool(
        stripe_account
        and stripe_account.payouts_enabled
        and stripe_account.status == CoachStripeAccount.AccountStatus.ACTIVE
    )

    transactions = WalletTransaction.objects.filter(wallet=wallet).order_by('-created_at')[:10]
    payout_requests = PayoutRequest.objects.filter(coach=coach_profile).order_by('-requested_at')[:10]

    return {
        "wallet_id": wallet.id,
        "coach_id": coach_profile.id,
        "pending_balance": f"{wallet.pending_balance:.2f}",
        "withdrawable_balance": f"{wallet.withdrawable_balance:.2f}",
        "total_balance": f"{wallet.total_balance:.2f}",
        "currency": wallet.currency,
        "stripe_payouts_enabled": stripe_ready,
        "recent_transactions": [
            {
                "id": str(tx.id),
                "transaction_type": tx.transaction_type,
                "gross_amount": f"{tx.gross_amount:.2f}",
                "commission_rate": f"{tx.commission_rate:.2f}%",
                "commission_amount": f"{tx.commission_amount:.2f}",
                "net_amount": f"{tx.amount:.2f}",
                "description": tx.description or "",
                "created_at": tx.created_at
            }
            for tx in transactions
        ],
        "recent_payouts": [
            {
                "id": str(pr.id),
                "amount": f"{pr.amount:.2f}",
                "currency": pr.currency,
                "status": pr.status,
                "stripe_transfer_id": pr.stripe_transfer_id,
                "rejection_reason": pr.rejection_reason,
                "requested_at": pr.requested_at,
                "processed_at": pr.processed_at
            }
            for pr in payout_requests
        ]
    }


def credit_pending_booking_earning(booking: BookingSession, payment) -> WalletTransaction:
    """
    Called upon successful payment webhook.
    1. Reads session commission from SiteSetting.
    2. Calculates commission amount and net coach earnings.
    3. Adds net coach earnings to CoachWallet.pending_balance.
    4. Logs a SESSION_PENDING_CREDIT WalletTransaction.
    """
    coach = booking.coach
    site_setting = SiteSetting.get_settings()
    commission_rate = Decimal(str(site_setting.session_commision))
    gross_amount = Decimal(str(payment.amount))

    commission_amount = (gross_amount * commission_rate) / Decimal('100.00')
    net_coach_amount = gross_amount - commission_amount

    with transaction.atomic():
        wallet, _ = CoachWallet.objects.select_for_update().get_or_create(coach=coach)
        
        # Check if already credited for this booking to ensure idempotency
        existing_tx = WalletTransaction.objects.filter(
            wallet=wallet,
            booking=booking,
            transaction_type=WalletTransaction.TransactionType.SESSION_PENDING_CREDIT
        ).first()
        if existing_tx:
            return existing_tx

        wallet.pending_balance += net_coach_amount
        wallet.save(update_fields=['pending_balance', 'updated_at'])

        tx = WalletTransaction.objects.create(
            wallet=wallet,
            booking=booking,
            transaction_type=WalletTransaction.TransactionType.SESSION_PENDING_CREDIT,
            gross_amount=gross_amount,
            commission_rate=commission_rate,
            commission_amount=commission_amount,
            amount=net_coach_amount,
            description=f"Pending credit for booking {booking.id} (Gross: ${gross_amount:.2f}, Commission: {commission_rate:.2f}%)"
        )
        return tx


def release_booking_earning(booking: BookingSession) -> Optional[WalletTransaction]:
    """
    Called when a booking session is marked COMPLETED.
    Transfers net earnings from pending_balance to withdrawable_balance.
    """
    coach = booking.coach
    with transaction.atomic():
        wallet, _ = CoachWallet.objects.select_for_update().get_or_create(coach=coach)

        # Find the original pending credit transaction for this booking
        pending_tx = WalletTransaction.objects.filter(
            wallet=wallet,
            booking=booking,
            transaction_type=WalletTransaction.TransactionType.SESSION_PENDING_CREDIT
        ).first()

        if not pending_tx:
            return None

        # Check if release has already occurred
        release_tx = WalletTransaction.objects.filter(
            wallet=wallet,
            booking=booking,
            transaction_type=WalletTransaction.TransactionType.SESSION_AVAILABLE_RELEASE
        ).first()
        if release_tx:
            return release_tx

        net_amount = pending_tx.amount

        # Move from pending to withdrawable
        wallet.pending_balance = max(Decimal('0.00'), wallet.pending_balance - net_amount)
        wallet.withdrawable_balance += net_amount
        wallet.save(update_fields=['pending_balance', 'withdrawable_balance', 'updated_at'])

        tx = WalletTransaction.objects.create(
            wallet=wallet,
            booking=booking,
            transaction_type=WalletTransaction.TransactionType.SESSION_AVAILABLE_RELEASE,
            gross_amount=pending_tx.gross_amount,
            commission_rate=pending_tx.commission_rate,
            commission_amount=pending_tx.commission_amount,
            amount=net_amount,
            description=f"Earnings released for completed booking {booking.id}"
        )
        return tx


def create_payout_request(coach_profile: CoachProfile, amount: Decimal) -> PayoutRequest:
    """
    Validates coach eligibility and creates a PayoutRequest.
    - Coach must have a connected Stripe account with payouts_enabled.
    - Amount must be > 0 and <= withdrawable_balance.
    - Holds/deducts requested amount from withdrawable_balance so it cannot be double requested.
    """
    if amount <= Decimal('0.00'):
        raise serializers.ValidationError({"amount": "Payout amount must be greater than zero."})

    from apps.finance.services.entitlements import check_earnings_payout_entitlement
    check_earnings_payout_entitlement(coach_profile.user)

    # Check coach stripe account
    stripe_account = getattr(coach_profile, 'stripe_account', None)
    if not stripe_account or not stripe_account.payouts_enabled:
        raise serializers.ValidationError({
            "detail": "You must connect an active Stripe account with payouts enabled before requesting a payout."
        })

    with transaction.atomic():
        wallet = CoachWallet.objects.select_for_update().filter(coach=coach_profile).first()
        if not wallet or wallet.withdrawable_balance < amount:
            current_balance = wallet.withdrawable_balance if wallet else Decimal('0.00')
            raise serializers.ValidationError({
                "amount": f"Insufficient withdrawable balance. You have ${current_balance:.2f} available for payout."
            })

        # Reserve funds by deducting from withdrawable_balance and holding
        wallet.withdrawable_balance -= amount
        wallet.save(update_fields=['withdrawable_balance', 'updated_at'])

        payout_req = PayoutRequest.objects.create(
            coach=coach_profile,
            amount=amount,
            currency=wallet.currency,
            status=PayoutRequest.PayoutStatus.PENDING
        )

        WalletTransaction.objects.create(
            wallet=wallet,
            payout_request=payout_req,
            transaction_type=WalletTransaction.TransactionType.PAYOUT_HOLD,
            gross_amount=amount,
            commission_rate=Decimal('0.00'),
            commission_amount=Decimal('0.00'),
            amount=-amount,
            description=f"Funds held for payout request {payout_req.id}"
        )

        try:
            from apps.dashboard.services.admin_notification_service import create_admin_notification
            from apps.main.models import AdminNotification
            coach_display_name = coach_profile.name or (coach_profile.user.email if hasattr(coach_profile, 'user') else 'Coach')
            create_admin_notification(
                title=f"New Payout Request: ${amount:.2f}",
                message=f"Coach {coach_display_name} has requested a payout of ${amount:.2f} {wallet.currency}.",
                notification_type=AdminNotification.NotificationType.PAYOUT_REQUEST,
                target_id=str(payout_req.id),
                metadata={
                    "payout_request_id": str(payout_req.id),
                    "coach_id": str(coach_profile.id),
                    "amount": str(amount),
                    "currency": wallet.currency
                }
            )
        except Exception:
            pass

        return payout_req


def list_coach_payout_history(coach_profile: CoachProfile):
    """
    Returns queryset of all payout requests for this coach.
    """
    return PayoutRequest.objects.filter(coach=coach_profile).order_by('-requested_at')


def list_coach_wallet_transactions(coach_profile: CoachProfile):
    """
    Returns queryset of all transactions for this coach's wallet.
    """
    wallet = get_or_create_coach_wallet(coach_profile)
    return WalletTransaction.objects.filter(wallet=wallet).order_by('-created_at')


def credit_call_earning(coach_profile: CoachProfile, gross_amount: Decimal, call=None) -> WalletTransaction:
    """
    Credits coach wallet for a completed pay-per-call.
    Deducts call_commission_percentage and deposits directly to withdrawable_balance.
    """
    site_setting = SiteSetting.get_settings()
    commission_rate = Decimal(str(site_setting.call_commission_percentage or '0.00'))
    gross_dec = Decimal(str(gross_amount))
    commission_amount = (gross_dec * commission_rate) / Decimal('100.00')
    net_amount = gross_dec - commission_amount

    with transaction.atomic():
        wallet, _ = CoachWallet.objects.select_for_update().get_or_create(coach=coach_profile)
        wallet.withdrawable_balance += net_amount
        wallet.save(update_fields=['withdrawable_balance', 'updated_at'])

        tx = WalletTransaction.objects.create(
            wallet=wallet,
            call=call,
            transaction_type=WalletTransaction.TransactionType.CALL_EARNING,
            gross_amount=gross_dec,
            commission_rate=commission_rate,
            commission_amount=commission_amount,
            amount=net_amount,
            description=f"Earnings from pay-per-call (Gross: ${gross_dec:.2f}, Fee: {commission_rate:.2f}%)"
        )
        return tx


def credit_text_earning(coach_profile: CoachProfile, gross_amount: Decimal, text_usage=None, description: Optional[str] = None) -> WalletTransaction:
    """
    Credits coach wallet for pay-per-text earnings.
    Deducts text_commission_percentage and deposits directly to withdrawable_balance.
    """
    site_setting = SiteSetting.get_settings()
    commission_rate = Decimal(str(site_setting.text_commission_percentage or '0.00'))
    gross_dec = Decimal(str(gross_amount))
    commission_amount = (gross_dec * commission_rate) / Decimal('100.00')
    net_amount = gross_dec - commission_amount

    with transaction.atomic():
        wallet, _ = CoachWallet.objects.select_for_update().get_or_create(coach=coach_profile)
        wallet.withdrawable_balance += net_amount
        wallet.save(update_fields=['withdrawable_balance', 'updated_at'])

        desc = description or f"Earnings from pay-per-text (Gross: ${gross_dec:.2f}, Fee: {commission_rate:.2f}%)"
        tx = WalletTransaction.objects.create(
            wallet=wallet,
            text_usage=text_usage,
            transaction_type=WalletTransaction.TransactionType.TEXT_EARNING,
            gross_amount=gross_dec,
            commission_rate=commission_rate,
            commission_amount=commission_amount,
            amount=net_amount,
            description=desc
        )
        return tx

