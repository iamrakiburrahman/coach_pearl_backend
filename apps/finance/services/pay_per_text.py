import datetime
from decimal import Decimal
from typing import Optional, Dict, Any, List
from django.utils import timezone
from django.db import transaction, models
from django.db.models import Sum
from rest_framework import serializers

from apps.finance.models import TextAuthorization, TextMessageUsage, UserPaymentProfile
from apps.coaches.models import CoachProfile
from apps.main.models import SiteSetting
from apps.coaches.services.wallet import credit_text_earning
from apps.finance.services.payment_method import get_or_create_user_payment_profile
from apps.finance.services.stripe_utils import (
    create_stripe_pre_authorization,
    increment_stripe_pre_authorization,
    capture_stripe_pre_authorization,
    cancel_stripe_pre_authorization,
    sync_pending_payment_intent_authorization,
)


def get_active_text_authorization(user) -> Optional[TextAuthorization]:
    """
    Returns an active text authorization for the user that is not expired and has remaining balance.
    Reconciles any non-expired PENDING authorization with Stripe first so newly confirmed
    top-up holds are promoted even when an older, smaller AUTHORIZED hold exists.
    """
    now_dt = timezone.now()
    pending = TextAuthorization.objects.filter(
        user=user,
        status=TextAuthorization.AuthStatus.PENDING,
        valid_until__gt=now_dt
    ).order_by('-created_at').first()
    if pending:
        sync_pending_payment_intent_authorization(
            pending, TextAuthorization.AuthStatus.AUTHORIZED
        )

    return TextAuthorization.objects.filter(
        user=user,
        status=TextAuthorization.AuthStatus.AUTHORIZED,
        valid_until__gt=now_dt
    ).filter(
        models.Q(used_amount__lt=models.F('authorized_amount'))
    ).order_by('-created_at').first()


def get_or_create_daily_text_authorization(
    user,
    hold_amount: Decimal = Decimal('30.00')
) -> TextAuthorization:
    """
    Authorizes a fixed amount (default $30 USD) for the user to send text messages today.
    The hold is valid until the end of the day (23:59:59 in local/UTC time).
    """
    active_auth = get_active_text_authorization(user)
    if active_auth and active_auth.remaining_amount >= hold_amount:
        return active_auth

    if hold_amount <= Decimal('0.00'):
        raise serializers.ValidationError({"hold_amount": "Hold amount must be greater than zero."})

    gross_auth = hold_amount.quantize(Decimal('0.01'))
    amount_cents = int(gross_auth * 100)

    payment_profile = get_or_create_user_payment_profile(user)
    pm_id = payment_profile.default_payment_method_id

    # Compute valid_until as end of today (23:59:59)
    now_dt = timezone.now()
    end_of_day = timezone.make_aware(
        datetime.datetime.combine(now_dt.date(), datetime.time.max),
        timezone.get_current_timezone()
    )

    metadata = {
        "user_id": str(user.id),
        "type": "pay_per_text",
        "hold_amount": str(gross_auth),
        "valid_until": end_of_day.isoformat()
    }

    stripe_intent = create_stripe_pre_authorization(
        amount_cents=amount_cents,
        customer_id=payment_profile.stripe_customer_id,
        payment_method_id=pm_id,
        metadata=metadata,
        description=f"Daily text pre-auth hold (${gross_auth:.2f})"
    )

    is_confirmed = (stripe_intent.get("status") in ["requires_capture", "succeeded"])
    status = TextAuthorization.AuthStatus.AUTHORIZED if is_confirmed else TextAuthorization.AuthStatus.PENDING

    text_auth = TextAuthorization.objects.create(
        user=user,
        stripe_payment_intent_id=stripe_intent["id"],
        client_secret=stripe_intent.get("client_secret", ""),
        status=status,
        authorized_amount=gross_auth,
        used_amount=Decimal('0.00'),
        valid_until=end_of_day
    )

    return text_auth


def record_text_message_usage(sender, recipient, message_obj, conversation=None) -> Optional[TextMessageUsage]:
    """
    Validates and logs pay-per-text usage if sender is a user and recipient is a coach.
    Free incoming: Coach replies are free. User-to-user is free.
    Also free whenever the coach has activated the Free toggle for this conversation.
    """
    # If sender is coach, free
    if getattr(sender, 'role', '') == 'coach' or hasattr(sender, 'coach_profile'):
        return None

    # If coach enabled Free messaging mode on this conversation, skip charging
    conv = conversation or getattr(message_obj, 'conversation', None)
    if conv is not None and getattr(conv, 'is_free_for_seeker', False):
        return None

    # Check if recipient is a coach
    coach_profile = getattr(recipient, 'coach_profile', None)
    if not coach_profile:
        return None

    if not coach_profile.verified or coach_profile.status != 'approved' or not recipient.is_active:
        return None

    if not getattr(coach_profile, 'is_per_text_active', True):
        raise serializers.ValidationError({
            "detail": "This coach has currently turned off pay-per-text messaging.",
            "code": "pay_per_text_disabled",
        })

    rate = coach_profile.per_text_rate or Decimal('0.00')
    if rate <= Decimal('0.00'):
        return None

    message_text = getattr(message_obj, 'message', '') or ''
    char_count = len(message_text)
    if char_count <= 0:
        return None

    message_cost = (rate * Decimal(char_count)).quantize(Decimal('0.01'))
    if message_cost <= Decimal('0.00'):
        return None

    with transaction.atomic():
        # Retrieve or auto-create active authorization for user
        text_auth = get_active_text_authorization(sender)
        if not text_auth:
            text_auth = get_or_create_daily_text_authorization(
                sender,
                hold_amount=max(Decimal('30.00'), message_cost).quantize(Decimal('0.01')),
            )

        if text_auth.status != TextAuthorization.AuthStatus.AUTHORIZED:
            raise serializers.ValidationError({
                "detail": "Text authorization is pending payment confirmation.",
                "client_secret": text_auth.client_secret
            })

        # Lock text_auth for concurrent updates
        text_auth = TextAuthorization.objects.select_for_update().get(id=text_auth.id)
        if text_auth.remaining_amount < message_cost:
            shortfall = (message_cost - text_auth.remaining_amount).quantize(Decimal('0.01'))
            top_up_amount = max(Decimal('30.00'), shortfall).quantize(Decimal('0.01'))
            new_total_amount = (text_auth.authorized_amount + top_up_amount).quantize(Decimal('0.01'))
            new_total_cents = int(new_total_amount * 100)
            try:
                increment_stripe_pre_authorization(
                    payment_intent_id=text_auth.stripe_payment_intent_id,
                    new_amount_cents=new_total_cents,
                )
                text_auth.authorized_amount = new_total_amount
                text_auth.save(update_fields=['authorized_amount'])
            except serializers.ValidationError:
                # Fallback if card/issuer does not support incremental auth on this PaymentIntent
                text_auth = get_or_create_daily_text_authorization(
                    sender,
                    hold_amount=top_up_amount,
                )
                if text_auth.status != TextAuthorization.AuthStatus.AUTHORIZED:
                    raise serializers.ValidationError({
                        "detail": "Text authorization is pending payment confirmation.",
                        "client_secret": text_auth.client_secret,
                    })
                text_auth = TextAuthorization.objects.select_for_update().get(id=text_auth.id)
                if text_auth.remaining_amount < message_cost:
                    raise serializers.ValidationError({
                        "detail": f"Insufficient text authorization balance (${text_auth.remaining_amount:.2f} remaining, message costs ${message_cost:.2f}). Please authorize additional funds."
                    })

        text_auth.used_amount += message_cost
        text_auth.save(update_fields=['used_amount'])

        site_setting = SiteSetting.get_settings()
        comm_rate = Decimal(str(site_setting.text_commission_percentage or '0.00'))
        platform_fee = ((message_cost * comm_rate) / Decimal('100.00')).quantize(Decimal('0.01'))
        coach_earning = message_cost - platform_fee

        usage = TextMessageUsage.objects.create(
            text_authorization=text_auth,
            message=message_obj,
            sender=sender,
            coach=coach_profile,
            rate=rate,
            amount=message_cost,
            commission_rate=comm_rate,
            platform_fee=platform_fee,
            coach_earning=coach_earning,
            is_settled=False
        )
        return usage


def settle_text_authorization(text_auth: TextAuthorization) -> TextAuthorization:
    """
    Settles a daily text authorization:
    1. Captures total used amount in a single Stripe capture.
    2. Releases remaining hold.
    3. Multi-coach distribution: Distributes earnings to all coaches whose messages were sent today.
    """
    if text_auth.status == TextAuthorization.AuthStatus.SETTLED:
        return text_auth

    with transaction.atomic():
        text_auth = TextAuthorization.objects.select_for_update().get(id=text_auth.id)
        total_used = text_auth.used_amount

        # Capture on Stripe
        amount_cents = int(total_used * 100)
        capture_stripe_pre_authorization(text_auth.stripe_payment_intent_id, amount_cents)

        # Distribute earnings to each coach
        unsettled_usages = text_auth.usages.filter(is_settled=False).select_related('coach')
        
        # Group by coach
        coach_totals: Dict[str, Dict[str, Any]] = {}
        for usage in unsettled_usages:
            cid = str(usage.coach_id)
            if cid not in coach_totals:
                coach_totals[cid] = {
                    "coach": usage.coach,
                    "gross": Decimal('0.00'),
                    "usages": []
                }
            coach_totals[cid]["gross"] += usage.amount
            coach_totals[cid]["usages"].append(usage)

        for cid, data in coach_totals.items():
            coach_obj = data["coach"]
            gross_sum = data["gross"]
            desc = f"Earnings from {len(data['usages'])} pay-per-text messages (Gross: ${gross_sum:.2f})"
            credit_text_earning(coach_profile=coach_obj, gross_amount=gross_sum, description=desc)

        unsettled_usages.update(is_settled=True)

        text_auth.status = TextAuthorization.AuthStatus.SETTLED
        text_auth.captured_amount = total_used
        text_auth.settled_at = timezone.now()
        text_auth.save(update_fields=['status', 'captured_amount', 'settled_at'])

    return text_auth


def settle_all_expired_text_authorizations() -> int:
    """
    Scans and settles all text authorizations that have expired or reached the end of the day.
    Suitable for running via cron or management command.
    """
    now_dt = timezone.now()
    expired_auths = TextAuthorization.objects.filter(
        status=TextAuthorization.AuthStatus.AUTHORIZED,
        valid_until__lte=now_dt
    )
    count = 0
    for auth in expired_auths:
        settle_text_authorization(auth)
        count += 1
    return count
