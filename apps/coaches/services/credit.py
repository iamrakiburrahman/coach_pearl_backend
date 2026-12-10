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

    has_user_replied = bool(
        conversation and conversation.messages.filter(sender=recipient_user).exists()
    )
    is_paid_client = has_paid_client_relationship(coach_profile, recipient_user)
    from apps.finance.services.entitlements import has_unlimited_cold_start_messages
    unlimited_cold = has_unlimited_cold_start_messages(coach_user)
    requires_cold_credit = not has_user_replied and not is_paid_client and not unlimited_cold

    return {
        "is_paid_client": is_paid_client,
        "has_existing_conversation": has_user_replied,
        "has_user_replied": has_user_replied,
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

    if conversation is not None and conversation.messages.filter(sender=recipient).exists():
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


def _resolve_active_credit_pack(pack_id: str):
    """Resolves an active CreditPack by UUID or slug."""
    import uuid
    from apps.coaches.models import CreditPack

    key = (pack_id or "").strip()
    if not key:
        return None
    qs = CreditPack.objects.filter(is_active=True)
    try:
        uid = uuid.UUID(key)
        pack = qs.filter(id=uid).first()
        if pack:
            return pack
    except (ValueError, TypeError):
        pass
    return qs.filter(slug__iexact=key).first()


def list_coach_credit_packs(coach_profile: CoachProfile) -> Dict[str, Any]:
    """Returns active DB credit packs, current balance, and saved payment card info."""
    from apps.coaches.models import CreditPack
    from apps.finance.services.payment_method import get_or_create_user_payment_profile

    credit = get_or_create_coach_cold_message_credit(coach_profile)
    profile = get_or_create_user_payment_profile(coach_profile.user)
    has_saved_card = bool(profile.default_payment_method_id)
    saved_card = (
        {
            "brand": profile.card_brand or "Card",
            "last4": profile.card_last4 or "",
            "exp_month": profile.card_exp_month,
            "exp_year": profile.card_exp_year,
        }
        if has_saved_card
        else None
    )

    packs = [
        {
            "id": str(pack.id),
            "slug": pack.slug,
            "name": pack.name,
            "credits": pack.credits,
            "price": str(pack.price),
            "currency": pack.currency,
        }
        for pack in CreditPack.objects.filter(is_active=True).order_by(
            "sort_order", "credits", "price", "created_at"
        )
    ]
    return {
        "coach_id": str(coach_profile.id),
        "balance": credit.balance,
        "cold_message_credits": credit.balance,
        "updated_at": credit.updated_at,
        "has_saved_card": has_saved_card,
        "saved_card": saved_card,
        "packs": packs,
    }


def initiate_coach_credit_checkout(
    coach_profile: CoachProfile,
    pack_id: str,
    *,
    use_saved_card: bool = True,
) -> Dict[str, Any]:
    """
    Creates a CoachCreditPurchase and PaymentIntent for buying a CreditPack.
    When use_saved_card=True and the user already has a saved default card,
    attempts an off-session charge immediately and fulfills credits right away
    if confirmed; otherwise returns client_secret for card entry / 3DS.
    """
    import uuid
    from decimal import Decimal
    from apps.coaches.models import CoachCreditPurchase
    from apps.finance.services.payment_method import get_or_create_user_payment_profile
    from apps.finance.services.stripe_utils import get_stripe, is_mock_stripe

    pack = _resolve_active_credit_pack(pack_id)
    if not pack:
        raise ValidationError({"pack_id": "Invalid or inactive credit pack selected."})

    amount_dec = Decimal(str(pack.price))
    profile = get_or_create_user_payment_profile(coach_profile.user)
    saved_pm_id = (profile.default_payment_method_id or "").strip()
    attempt_saved_card = bool(use_saved_card and saved_pm_id)

    purchase = CoachCreditPurchase.objects.create(
        coach=coach_profile,
        pack_id=pack.slug or str(pack.id),
        credits=pack.credits,
        amount=amount_dec,
        currency=pack.currency,
        status=CoachCreditPurchase.PurchaseStatus.PENDING,
    )

    pi_id = ""
    client_secret = ""
    charged_immediately = False

    if is_mock_stripe() or (profile.stripe_customer_id or "").startswith("cus_mock_") or (
        attempt_saved_card and saved_pm_id.startswith("pm_mock_")
    ):
        pi_id = f"pi_mock_credit_{uuid.uuid4().hex[:14]}"
        client_secret = f"{pi_id}_secret_{uuid.uuid4().hex[:10]}"
        charged_immediately = attempt_saved_card
    else:
        st = get_stripe()
        metadata = {
            "purchase_id": str(purchase.id),
            "coach_id": str(coach_profile.id),
            "pack_id": str(pack.id),
            "pack_slug": pack.slug or "",
            "credits": str(pack.credits),
            "type": "cold_credit_pack",
        }
        description = f"Coach Pearl {pack.name} ({pack.credits} Credits)"

        if attempt_saved_card:
            try:
                pi = st.PaymentIntent.create(
                    amount=int(amount_dec * 100),
                    currency=pack.currency.lower(),
                    customer=profile.stripe_customer_id,
                    payment_method=saved_pm_id,
                    off_session=True,
                    confirm=True,
                    description=description,
                    metadata=metadata,
                )
                pi_id = pi.id
                client_secret = getattr(pi, "client_secret", "") or ""
                charged_immediately = getattr(pi, "status", None) == "succeeded"
            except Exception as exc:
                err_obj = getattr(exc, "error", None)
                err_pi = getattr(err_obj, "payment_intent", None) if err_obj else None
                if err_pi and getattr(err_pi, "client_secret", None):
                    pi_id = err_pi.id
                    client_secret = err_pi.client_secret
                else:
                    purchase.status = CoachCreditPurchase.PurchaseStatus.FAILED
                    purchase.save(update_fields=["status"])
                    msg = getattr(exc, "user_message", None) or str(exc)
                    raise ValidationError({
                        "detail": f"Your saved card could not be charged: {msg}. Please try another card."
                    })
        else:
            try:
                pi = st.PaymentIntent.create(
                    amount=int(amount_dec * 100),
                    currency=pack.currency.lower(),
                    customer=profile.stripe_customer_id,
                    automatic_payment_methods={"enabled": True},
                    description=description,
                    metadata=metadata,
                )
                pi_id = pi.id
                client_secret = pi.client_secret
            except Exception as exc:
                purchase.status = CoachCreditPurchase.PurchaseStatus.FAILED
                purchase.save(update_fields=["status"])
                raise ValidationError({"detail": f"Failed to start credit checkout: {exc}"})

    purchase.stripe_payment_intent_id = pi_id
    purchase.save(update_fields=["stripe_payment_intent_id"])

    new_balance = None
    final_status = purchase.status
    if charged_immediately:
        fulfilled = fulfill_coach_credit_purchase(str(purchase.id))
        final_status = fulfilled["status"]
        new_balance = fulfilled["balance"]

    return {
        "purchase_id": str(purchase.id),
        "pack_id": str(pack.id),
        "pack_name": pack.name,
        "credits": pack.credits,
        "amount": str(amount_dec),
        "currency": pack.currency,
        "payment_intent_id": pi_id,
        "client_secret": client_secret,
        "customer_id": profile.stripe_customer_id,
        "status": final_status,
        "charged_saved_card": charged_immediately,
        "credits_added": pack.credits if charged_immediately else 0,
        "balance": new_balance,
    }


def fulfill_coach_credit_purchase(purchase_or_pi_id: str) -> Dict[str, Any]:
    """Idempotently marks a CoachCreditPurchase succeeded and grants cold message credits."""
    import uuid
    from django.utils import timezone
    from apps.coaches.models import CoachCreditPurchase

    lookup = (purchase_or_pi_id or "").strip()
    with transaction.atomic():
        qs = CoachCreditPurchase.objects.select_for_update().select_related("coach")
        purchase = qs.filter(stripe_payment_intent_id=lookup).first()
        if not purchase:
            try:
                purchase = qs.filter(id=uuid.UUID(lookup)).first()
            except (ValueError, TypeError):
                purchase = None
        if not purchase:
            raise ValidationError({"detail": "Credit purchase record not found."})

        if purchase.status == CoachCreditPurchase.PurchaseStatus.SUCCEEDED:
            wallet = get_or_create_coach_cold_message_credit(purchase.coach)
            return {
                "purchase_id": str(purchase.id),
                "status": purchase.status,
                "credits_added": purchase.credits,
                "balance": wallet.balance,
                "cold_message_credits": wallet.balance,
            }

        purchase.status = CoachCreditPurchase.PurchaseStatus.SUCCEEDED
        purchase.completed_at = timezone.now()
        purchase.save(update_fields=["status", "completed_at"])

        wallet = add_cold_message_credits(
            coach_profile=purchase.coach,
            amount=purchase.credits,
            transaction_type=ColdMessageCreditTransaction.TransactionType.MANUAL_PURCHASE,
            description=f"Purchased {purchase.credits} cold message credits ({purchase.pack_id})",
        )
        try:
            from apps.main.services.notification_service import create_user_notification
            create_user_notification(
                purchase.coach.user,
                title="Credits Purchased",
                body=f"Added {purchase.credits} cold-message credits (${purchase.amount} {purchase.currency}). New balance: {wallet.balance}.",
                notif_type="PAYMENT",
            )
        except Exception:
            pass
        return {
            "purchase_id": str(purchase.id),
            "status": purchase.status,
            "credits_added": purchase.credits,
            "balance": wallet.balance,
            "cold_message_credits": wallet.balance,
        }


def confirm_coach_credit_purchase(
    coach_profile: CoachProfile,
    *,
    purchase_id: Optional[str] = None,
    payment_intent_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Verifies a Stripe PaymentIntent and fulfills the coach's credit pack."""
    from apps.coaches.models import CoachCreditPurchase
    from apps.finance.services.stripe_utils import get_stripe, is_mock_stripe

    qs = CoachCreditPurchase.objects.filter(coach=coach_profile)
    if purchase_id:
        purchase = qs.filter(id=purchase_id).first()
    elif payment_intent_id:
        purchase = qs.filter(stripe_payment_intent_id=payment_intent_id).first()
    else:
        purchase = qs.order_by("-created_at").first()

    if not purchase:
        raise ValidationError({"detail": "Credit purchase not found."})

    if purchase.status == CoachCreditPurchase.PurchaseStatus.SUCCEEDED:
        wallet = get_or_create_coach_cold_message_credit(coach_profile)
        return {
            "purchase_id": str(purchase.id),
            "status": purchase.status,
            "credits_added": purchase.credits,
            "balance": wallet.balance,
            "cold_message_credits": wallet.balance,
        }

    pi_id = (purchase.stripe_payment_intent_id or "").strip()
    paid = is_mock_stripe() or pi_id.startswith("pi_mock_credit_")
    if not paid:
        st = get_stripe()
        try:
            pi = st.PaymentIntent.retrieve(pi_id)
            paid = getattr(pi, "status", None) == "succeeded"
        except Exception as exc:
            raise ValidationError({"stripe_error": f"Unable to verify payment: {exc}"})

    if not paid:
        wallet = get_or_create_coach_cold_message_credit(coach_profile)
        return {
            "purchase_id": str(purchase.id),
            "status": purchase.status,
            "credits_added": 0,
            "balance": wallet.balance,
            "cold_message_credits": wallet.balance,
        }

    return fulfill_coach_credit_purchase(str(purchase.id))
