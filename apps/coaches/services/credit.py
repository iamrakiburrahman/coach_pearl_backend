import logging
from typing import Optional, Dict, Any
from django.db import transaction, models
from rest_framework.exceptions import ValidationError
from apps.coaches.models import (
    BookingSession,
    CoachProfile,
    CoachColdMessageCredit,
    ColdMessageCreditTransaction,
)

logger = logging.getLogger(__name__)


def is_coach_user(user) -> bool:
    """Returns True when the user account acts as a coach."""
    if not user:
        return False
    return getattr(user, 'role', '') == 'coach' or hasattr(user, 'coach_profile')


def has_paid_client_relationship(coach_profile: Optional[CoachProfile], client_user) -> bool:
    """
    Returns True if `client_user` has connected with `coach_profile` through
    any paid service or prior paid/client-initiated interaction:
    - A confirmed or completed BookingSession (or succeeded ServicePayment)
    - An accepted/completed Call or authorized/captured CallAuthorization
    - A pay-per-text usage record or prior message sent by the client to this coach
    """
    if not coach_profile or not client_user:
        return False

    if BookingSession.objects.filter(
        coach=coach_profile,
        user=client_user,
        status__in=['CONFIRMED', 'COMPLETED'],
    ).exists():
        return True

    from apps.finance.models import ServicePayment, CallAuthorization, TextMessageUsage
    if ServicePayment.objects.filter(
        coach=coach_profile,
        user=client_user,
        status='SUCCEEDED',
    ).exists():
        return True

    if CallAuthorization.objects.filter(
        user=client_user,
        coach=coach_profile,
        status__in=[
            CallAuthorization.AuthStatus.AUTHORIZED,
            CallAuthorization.AuthStatus.REAUTHORIZED,
            CallAuthorization.AuthStatus.CAPTURED,
        ],
    ).exists():
        return True

    if TextMessageUsage.objects.filter(
        sender=client_user,
        coach=coach_profile,
    ).exists():
        return True

    from apps.chat.models import Call, ConversationMessage
    coach_user_id = getattr(coach_profile, 'user_id', None)
    if coach_user_id:
        if Call.objects.filter(
            models.Q(caller=client_user, receiver_id=coach_user_id)
            | models.Q(caller_id=coach_user_id, receiver=client_user),
            status__in=[Call.CallStatus.ACCEPTED, Call.CallStatus.COMPLETED],
        ).exists():
            return True

        if ConversationMessage.objects.filter(
            conversation__type='DIRECT',
            sender=client_user,
            conversation__participants__user_id=coach_user_id,
        ).exists():
            return True

    return False


def get_coach_message_eligibility(coach_user, recipient_user, conversation=None) -> Dict[str, Any]:
    """
    Computes whether sending a message from `coach_user` to `recipient_user`
    requires deducting 1 cold-message credit.
    """
    coach_profile = getattr(coach_user, 'coach_profile', None)
    credit_balance = 0
    if coach_profile:
        credit_balance = get_or_create_coach_cold_message_credit(coach_profile).balance

    # Non-coach senders or coach-to-coach messages never consume coach cold credits.
    if not is_coach_user(coach_user) or is_coach_user(recipient_user) or not coach_profile:
        return {
            "is_paid_client": False,
            "has_existing_conversation": bool(conversation and conversation.messages.exists()),
            "requires_cold_credit": False,
            "cold_message_credits": credit_balance,
        }

    has_messages = bool(conversation and conversation.messages.exists())
    is_paid_client = has_paid_client_relationship(coach_profile, recipient_user)
    from apps.finance.services.entitlements import has_unlimited_cold_start_messages
    unlimited_cold = has_unlimited_cold_start_messages(coach_user)
    requires_cold_credit = not has_messages and not is_paid_client and not unlimited_cold

    return {
        "is_paid_client": is_paid_client,
        "has_existing_conversation": has_messages,
        "requires_cold_credit": requires_cold_credit,
        "has_unlimited_cold_credits": unlimited_cold,
        "cold_message_credits": credit_balance,
    }


def charge_coach_cold_credit_if_needed(sender, recipient, conversation) -> bool:
    """
    Deducts 1 cold-message credit if a coach sends the first message in a DIRECT
    conversation to a non-coach user who has NOT connected via any paid service.
    Must be called BEFORE inserting the new ConversationMessage inside an atomic block.
    Returns True if 1 credit was deducted, False if messaging is free.
    """
    if not recipient or not is_coach_user(sender) or is_coach_user(recipient):
        return False

    coach_profile = getattr(sender, 'coach_profile', None)
    if not coach_profile:
        return False

    if conversation is not None and conversation.messages.exists():
        return False

    if has_paid_client_relationship(coach_profile, recipient):
        return False

    from apps.finance.services.entitlements import has_unlimited_cold_start_messages
    if has_unlimited_cold_start_messages(sender):
        return False

    recipient_label = getattr(recipient, 'email', None) or str(recipient.id)
    deduct_cold_message_credits(
        coach_profile=coach_profile,
        amount=1,
        description=f"Cold start message to {recipient_label}",
    )
    return True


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
