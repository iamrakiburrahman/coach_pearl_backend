import logging
from typing import Optional, Dict, Any
from django.db import transaction
from rest_framework.exceptions import ValidationError
from apps.coaches.models import CoachProfile, CoachColdMessageCredit, ColdMessageCreditTransaction

logger = logging.getLogger(__name__)


def get_or_create_coach_cold_message_credit(coach_profile: CoachProfile) -> CoachColdMessageCredit:
    """
    Retrieves or initializes the CoachColdMessageCredit wallet for a coach.
    """
    credit, created = CoachColdMessageCredit.objects.get_or_create(coach=coach_profile)
    return credit


def get_coach_credit_overview(coach_profile: CoachProfile) -> Dict[str, Any]:
    """
    Returns the credit balance and overview details for the given coach profile.
    """
    credit = get_or_create_coach_cold_message_credit(coach_profile)
    return {
        "coach_id": str(coach_profile.id),
        "coach_name": coach_profile.name or (coach_profile.user.email if coach_profile.user else ""),
        "balance": credit.balance,
        "updated_at": credit.updated_at
    }


def add_cold_message_credits(
    coach_profile: CoachProfile,
    amount: int,
    transaction_type: str = ColdMessageCreditTransaction.TransactionType.SUBSCRIPTION_GRANT,
    description: Optional[str] = None
) -> CoachColdMessageCredit:
    """
    Atomically adds cold message credits to a coach's balance and records the transaction.
    Ready for integration with subscriptions and manual purchases.
    """
    if amount <= 0:
        raise ValidationError({"amount": "Credit amount to add must be positive."})

    with transaction.atomic():
        credit = CoachColdMessageCredit.objects.select_for_update().get_or_create(coach=coach_profile)[0]
        credit.balance += amount
        credit.save(update_fields=['balance', 'updated_at'])

        ColdMessageCreditTransaction.objects.create(
            credit_wallet=credit,
            amount=amount,
            balance_after=credit.balance,
            transaction_type=transaction_type,
            description=description or f"Added {amount} credits ({transaction_type})"
        )

    logger.info(f"Added {amount} cold message credits to Coach {coach_profile.id}. New balance: {credit.balance}")
    return credit


def deduct_cold_message_credits(
    coach_profile: CoachProfile,
    amount: int = 1,
    description: Optional[str] = None
) -> CoachColdMessageCredit:
    """
    Atomically deducts cold message credits from a coach's balance.
    Raises ValidationError if insufficient credits.
    """
    if amount <= 0:
        raise ValidationError({"amount": "Credit amount to deduct must be positive."})

    with transaction.atomic():
        credit = CoachColdMessageCredit.objects.select_for_update().get_or_create(coach=coach_profile)[0]
        if credit.balance < amount:
            raise ValidationError({"detail": f"Insufficient cold message credits. Current balance: {credit.balance}, required: {amount}."})

        credit.balance -= amount
        credit.save(update_fields=['balance', 'updated_at'])

        ColdMessageCreditTransaction.objects.create(
            credit_wallet=credit,
            amount=-amount,
            balance_after=credit.balance,
            transaction_type=ColdMessageCreditTransaction.TransactionType.MESSAGE_SENT,
            description=description or f"Deducted {amount} credits for cold message"
        )

    logger.info(f"Deducted {amount} cold message credits from Coach {coach_profile.id}. New balance: {credit.balance}")
    return credit
