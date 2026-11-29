import uuid
from decimal import Decimal
from typing import Optional, Dict, Any, Tuple
from django.utils import timezone
from django.shortcuts import get_object_or_404
from django.db import transaction
from rest_framework import serializers

from apps.finance.models import CallAuthorization, UserPaymentProfile
from apps.coaches.models import CoachProfile
from apps.main.models import SiteSetting
from apps.coaches.services.wallet import credit_call_earning
from apps.finance.services.payment_method import get_or_create_user_payment_profile
from apps.finance.services.stripe_utils import (
    create_stripe_pre_authorization,
    capture_stripe_pre_authorization,
    cancel_stripe_pre_authorization
)


def create_call_pre_authorization(
    user,
    coach_id: Any,
    duration_minutes: int = 15
) -> CallAuthorization:
    """
    Creates a Stripe pre-authorization hold for a call session.
    Hold amount = duration_minutes * coach.per_minute_rate.
    """
    if duration_minutes <= 0:
        raise serializers.ValidationError({"duration_minutes": "Duration must be greater than zero."})

    try:
        coach = CoachProfile.objects.get(id=coach_id)
    except (CoachProfile.DoesNotExist, ValueError):
        try:
            coach = CoachProfile.objects.get(user__id=coach_id)
        except (CoachProfile.DoesNotExist, ValueError):
            raise serializers.ValidationError({"coach_id": "Coach profile not found."})

    if coach.user_id == user.id:
        raise serializers.ValidationError({"coach_id": "You cannot call yourself."})

    if not coach.verified or coach.status != 'approved' or not coach.user.is_active:
        raise serializers.ValidationError({"detail": "Cannot call an unverified or inactive coach."})

    from apps.friends.services.friends import is_blocked_bidirectional
    if is_blocked_bidirectional(user, coach.user):
        raise serializers.ValidationError({"detail": "Cannot call this coach."})

    rate = coach.per_minute_rate or Decimal('0.00')
    if rate <= Decimal('0.00'):
        raise serializers.ValidationError({"detail": "This coach has not set a pay-per-call rate."})

    gross_auth_amount = (Decimal(duration_minutes) * rate).quantize(Decimal('0.01'))
    amount_cents = int(gross_auth_amount * 100)

    payment_profile = get_or_create_user_payment_profile(user)
    pm_id = payment_profile.default_payment_method_id

    # Create pre-authorization hold in Stripe
    metadata = {
        "user_id": str(user.id),
        "coach_id": str(coach.id),
        "type": "pay_per_call",
        "duration_minutes": str(duration_minutes),
        "rate_per_minute": str(rate),
    }

    stripe_intent = create_stripe_pre_authorization(
        amount_cents=amount_cents,
        customer_id=payment_profile.stripe_customer_id,
        payment_method_id=pm_id,
        metadata=metadata,
        description=f"Call pre-auth with Coach {coach.name or coach.id} ({duration_minutes} mins @ ${rate}/min)"
    )

    is_confirmed = (stripe_intent.get("status") in ["requires_capture", "succeeded"])
    status = CallAuthorization.AuthStatus.AUTHORIZED if is_confirmed else CallAuthorization.AuthStatus.PENDING

    site_setting = SiteSetting.get_settings()
    comm_rate = Decimal(str(site_setting.call_commission_percentage or '0.00'))

    call_auth = CallAuthorization.objects.create(
        user=user,
        coach=coach,
        stripe_payment_intent_id=stripe_intent["id"],
        client_secret=stripe_intent.get("client_secret", ""),
        status=status,
        rate_per_minute=rate,
        authorized_amount=gross_auth_amount,
        duration_authorized_seconds=duration_minutes * 60,
        commission_rate=comm_rate
    )

    return call_auth


def reauthorize_call_for_extension(
    call_auth: CallAuthorization,
    extension_minutes: int = 15
) -> Tuple[bool, Optional[str]]:
    """
    Attempts to re-authorize another chunk (e.g. 15 minutes) off-session behind the scenes
    when the call approaches its authorized limit (e.g. at the 14th minute).
    """
    if call_auth.status not in [CallAuthorization.AuthStatus.AUTHORIZED, CallAuthorization.AuthStatus.REAUTHORIZED]:
        return False, f"Call authorization is in state {call_auth.status} and cannot be extended."

    user = call_auth.user
    coach = call_auth.coach
    payment_profile = getattr(user, 'payment_profile', None)
    if not payment_profile or not payment_profile.default_payment_method_id:
        return False, "No saved payment method available for off-session extension."

    ext_amount = (Decimal(extension_minutes) * call_auth.rate_per_minute).quantize(Decimal('0.01'))
    amount_cents = int(ext_amount * 100)

    try:
        stripe_intent = create_stripe_pre_authorization(
            amount_cents=amount_cents,
            customer_id=payment_profile.stripe_customer_id,
            payment_method_id=payment_profile.default_payment_method_id,
            metadata={
                "user_id": str(user.id),
                "coach_id": str(coach.id),
                "type": "pay_per_call_extension",
                "original_auth_id": str(call_auth.id),
                "extension_minutes": str(extension_minutes)
            },
            description=f"Call extension hold with Coach {coach.name or coach.id} ({extension_minutes} mins)"
        )
    except Exception as e:
        call_auth.reauth_attempts += 1
        call_auth.save(update_fields=['reauth_attempts'])
        return False, str(e)

    if stripe_intent.get("status") not in ["requires_capture", "succeeded"]:
        call_auth.reauth_attempts += 1
        call_auth.save(update_fields=['reauth_attempts'])
        return False, "Stripe did not authorize the card extension."

    call_auth.reauth_payment_intent_id = stripe_intent["id"]
    call_auth.authorized_amount += ext_amount
    call_auth.duration_authorized_seconds += (extension_minutes * 60)
    call_auth.status = CallAuthorization.AuthStatus.REAUTHORIZED
    call_auth.reauth_attempts += 1
    call_auth.save(update_fields=[
        'reauth_payment_intent_id',
        'authorized_amount',
        'duration_authorized_seconds',
        'status',
        'reauth_attempts'
    ])

    return True, None


def settle_call_authorization(call) -> Optional[CallAuthorization]:
    """
    Settles a completed call:
    1. Computes exact second-by-second prorated billing: (duration_seconds / 60) * rate.
    2. Captures exact amount on Stripe pre-authorization hold.
    3. Releases uncaptured remainder automatically.
    4. Deducts call_commission_percentage and deposits net amount to CoachWallet.
    """
    call_auth = getattr(call, 'authorization', None)
    if not call_auth:
        # Check if caller had an active authorization for this coach
        call_auth = CallAuthorization.objects.filter(
            user=call.caller,
            coach__user=call.receiver,
            status__in=[CallAuthorization.AuthStatus.AUTHORIZED, CallAuthorization.AuthStatus.REAUTHORIZED]
        ).order_by('-created_at').first()

        if not call_auth:
            return None

        call_auth.call = call
        call_auth.save(update_fields=['call'])

    if call_auth.status == CallAuthorization.AuthStatus.CAPTURED:
        return call_auth

    duration_sec = call.duration_seconds if call.duration_seconds > 0 else call.compute_duration()
    if duration_sec <= 0:
        # If call was never connected / 0 seconds, release hold completely
        release_call_authorization(call_auth)
        return call_auth

    # Second-by-second prorated gross calculation
    seconds_dec = Decimal(str(duration_sec))
    rate_dec = call_auth.rate_per_minute
    gross_amount = ((seconds_dec / Decimal('60.00')) * rate_dec).quantize(Decimal('0.01'))
    gross_amount = min(gross_amount, call_auth.authorized_amount)

    initial_auth_amount = (Decimal(900) / Decimal('60.00') * rate_dec).quantize(Decimal('0.01'))

    with transaction.atomic():
        if gross_amount <= initial_auth_amount or not call_auth.reauth_payment_intent_id:
            # Capture on primary intent
            capture_stripe_pre_authorization(
                call_auth.stripe_payment_intent_id,
                int(gross_amount * 100)
            )
            # If a secondary intent existed, release it
            if call_auth.reauth_payment_intent_id:
                cancel_stripe_pre_authorization(call_auth.reauth_payment_intent_id)
        else:
            # First intent captured in full
            capture_stripe_pre_authorization(
                call_auth.stripe_payment_intent_id,
                int(initial_auth_amount * 100)
            )
            # Remainder captured on secondary intent
            secondary_amount = gross_amount - initial_auth_amount
            capture_stripe_pre_authorization(
                call_auth.reauth_payment_intent_id,
                int(secondary_amount * 100)
            )

        site_setting = SiteSetting.get_settings()
        comm_rate = Decimal(str(site_setting.call_commission_percentage or '0.00'))
        platform_fee = ((gross_amount * comm_rate) / Decimal('100.00')).quantize(Decimal('0.01'))
        coach_earning = gross_amount - platform_fee

        call_auth.status = CallAuthorization.AuthStatus.CAPTURED
        call_auth.captured_amount = gross_amount
        call_auth.commission_rate = comm_rate
        call_auth.platform_fee = platform_fee
        call_auth.coach_earning = coach_earning
        call_auth.captured_at = timezone.now()
        call_auth.save(update_fields=[
            'status',
            'captured_amount',
            'commission_rate',
            'platform_fee',
            'coach_earning',
            'captured_at'
        ])

        # Credit coach's wallet directly
        if gross_amount > Decimal('0.00'):
            credit_call_earning(coach_profile=call_auth.coach, gross_amount=gross_amount, call=call)

    return call_auth


def release_call_authorization(call_auth: CallAuthorization) -> CallAuthorization:
    """
    Releases all holds if call was not completed (e.g. cancelled, declined, or duration 0).
    """
    if call_auth.status in [CallAuthorization.AuthStatus.RELEASED, CallAuthorization.AuthStatus.CAPTURED]:
        return call_auth

    cancel_stripe_pre_authorization(call_auth.stripe_payment_intent_id)
    if call_auth.reauth_payment_intent_id:
        cancel_stripe_pre_authorization(call_auth.reauth_payment_intent_id)

    call_auth.status = CallAuthorization.AuthStatus.RELEASED
    call_auth.captured_amount = Decimal('0.00')
    call_auth.save(update_fields=['status', 'captured_amount'])
    return call_auth
