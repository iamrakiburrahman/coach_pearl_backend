from typing import Any, Dict, Optional

from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.finance.enums import normalize_feature_name_or_key
from apps.finance.models import Plan, Subscription
from apps.finance.services.subscription_service import (
    get_current_active_subscription,
    get_user_plan_type,
)


def get_plan_feature_config(
    subscription: Optional[Subscription],
    feature_key: str,
) -> Optional[Dict[str, Any]]:
    """
    Extracts normalized configuration for `feature_key` from `subscription.plan.features`.
    Returns {'feature_key': str, 'uses_limit': Optional[int], 'is_active': bool} or None.
    """
    if not subscription or not getattr(subscription, 'plan', None):
        return None

    target_key = normalize_feature_name_or_key(feature_key) or feature_key
    raw_features = getattr(subscription.plan, 'features', None) or []
    if not isinstance(raw_features, list):
        return None

    for item in raw_features:
        if isinstance(item, str):
            canonical = normalize_feature_name_or_key(item)
            if canonical == target_key:
                return {
                    'feature_key': canonical,
                    'uses_limit': None,
                    'is_active': True,
                }
        elif isinstance(item, dict):
            raw_name = item.get('feature_key') or item.get('feature_name') or item.get('name') or ''
            canonical = normalize_feature_name_or_key(str(raw_name))
            if canonical == target_key:
                return {
                    'feature_key': canonical,
                    'uses_limit': item.get('uses_limit', None),
                    'is_active': bool(item.get('is_active', True)),
                }
    return None


def _resolve_feature_access(
    user,
    feature_key: str,
    missing_sub_message: str,
    missing_feature_message: str,
) -> Optional[Dict[str, Any]]:
    """
    Shared entitlement resolver for plan-gated features.
    Returns None if enforcement is skipped (admin or no active plans exist for role),
    otherwise returns the active feature config dict or raises ValidationError.
    """
    if not user or getattr(user, 'is_staff', False) or getattr(user, 'is_superuser', False):
        return None

    active_sub = get_current_active_subscription(user)
    if active_sub is None:
        plan_type = get_user_plan_type(user)
        if Plan.objects.filter(type=plan_type, is_active=True).exists():
            raise ValidationError({
                'detail': missing_sub_message,
                'code': 'subscription_required',
            })
        return None

    feat = get_plan_feature_config(active_sub, feature_key)
    if not feat or not feat.get('is_active', False):
        raise ValidationError({
            'detail': missing_feature_message.format(plan_name=active_sub.plan.name),
            'code': 'feature_not_included',
        })

    return {
        'subscription': active_sub,
        'feature': feat,
    }


def _assert_within_limit(
    subscription: Subscription,
    uses_limit: Optional[int],
    used_count: int,
    limit_message: str,
) -> None:
    """Enforces numeric feature cap (`-1` or `None` means unlimited)."""
    if uses_limit is None or uses_limit == -1:
        return
    if used_count >= uses_limit:
        raise ValidationError({
            'detail': limit_message.format(
                plan_name=subscription.plan.name,
                limit=uses_limit,
            ),
            'code': 'plan_limit_reached',
        })


def has_daily_wisdom_entitlement(user) -> bool:
    """
    Returns True if the user is allowed to view Daily Wisdom under their active plan
    (or when no active USER plans are configured yet).
    """
    if not user or getattr(user, 'is_staff', False) or getattr(user, 'is_superuser', False):
        return True

    active_sub = get_current_active_subscription(user)
    if active_sub is None:
        return not Plan.objects.filter(type=Plan.PlanType.USER, is_active=True).exists()

    feat = get_plan_feature_config(active_sub, 'daily_wisdom')
    return bool(feat and feat.get('is_active', False))


def check_group_joining_entitlement(user) -> None:
    """Validates that `user` can join another group under their active subscription plan."""
    access = _resolve_feature_access(
        user=user,
        feature_key='group_joining',
        missing_sub_message='An active subscription plan is required to join groups.',
        missing_feature_message="Your '{plan_name}' plan does not include joining groups. Please upgrade your plan.",
    )
    if not access:
        return

    subscription = access['subscription']
    uses_limit = access['feature'].get('uses_limit')
    if uses_limit is not None and uses_limit != -1:
        from apps.groups.models import GroupMembership, MembershipRole
        joined_count = (
            GroupMembership.objects.filter(user=user)
            .exclude(role=MembershipRole.OWNER)
            .count()
        )
        _assert_within_limit(
            subscription=subscription,
            uses_limit=uses_limit,
            used_count=joined_count,
            limit_message="Your '{plan_name}' plan allows joining up to {limit} group(s). Please upgrade your plan to join more.",
        )


def check_journal_entry_entitlement(user) -> None:
    """Validates that `user` can create a new journal entry in the current subscription period."""
    access = _resolve_feature_access(
        user=user,
        feature_key='journal_entries',
        missing_sub_message='An active subscription plan is required to create journal entries.',
        missing_feature_message="Your '{plan_name}' plan does not include journal entries. Please upgrade your plan.",
    )
    if not access:
        return

    subscription = access['subscription']
    uses_limit = access['feature'].get('uses_limit')
    if uses_limit is not None and uses_limit != -1:
        from apps.user.models import Journal
        period_start = subscription.starts_at or subscription.created_at or timezone.now()
        entry_count = Journal.objects.filter(
            user_profile__user=user,
            created_at__gte=period_start,
        ).count()
        _assert_within_limit(
            subscription=subscription,
            uses_limit=uses_limit,
            used_count=entry_count,
            limit_message="Your '{plan_name}' plan allows up to {limit} journal entry/entries per cycle. Please upgrade your plan.",
        )


def check_earnings_payout_entitlement(user) -> None:
    """Validates that a coach can request a payout under their active subscription plan."""
    access = _resolve_feature_access(
        user=user,
        feature_key='earnings_payouts',
        missing_sub_message='An active coach subscription plan is required to request earnings payouts.',
        missing_feature_message="Your '{plan_name}' plan does not include earnings payouts. Please upgrade your plan.",
    )
    if not access:
        return

    subscription = access['subscription']
    uses_limit = access['feature'].get('uses_limit')
    if uses_limit is not None and uses_limit != -1:
        from apps.coaches.models import PayoutRequest
        period_start = subscription.starts_at or subscription.created_at or timezone.now()
        payout_count = (
            PayoutRequest.objects.filter(
                coach__user=user,
                requested_at__gte=period_start,
            )
            .exclude(status=PayoutRequest.PayoutStatus.REJECTED)
            .count()
        )
        _assert_within_limit(
            subscription=subscription,
            uses_limit=uses_limit,
            used_count=payout_count,
            limit_message="Your '{plan_name}' plan allows up to {limit} payout request(s) per cycle. Please upgrade your plan.",
        )


def has_unlimited_cold_start_messages(user) -> bool:
    """
    Returns True when a coach has an ACTIVE subscription with `cold_start_messages`
    enabled and `uses_limit == -1` (Unlimited).
    """
    if not user or get_user_plan_type(user) != Plan.PlanType.COACH:
        return False

    active_sub = get_current_active_subscription(user)
    if active_sub is None:
        return False

    feat = get_plan_feature_config(active_sub, 'cold_start_messages')
    return bool(
        feat
        and feat.get('is_active', False)
        and feat.get('uses_limit') == -1
    )


def grant_subscription_entitlements(subscription: Subscription) -> None:
    """
    Idempotently grants subscription perks upon activation (e.g. coach cold-start credits).
    """
    if not subscription or subscription.status != Subscription.SubscriptionStatus.ACTIVE:
        return
    if not subscription.plan or subscription.plan.type != Plan.PlanType.COACH:
        return

    feat = get_plan_feature_config(subscription, 'cold_start_messages')
    if not feat or not feat.get('is_active', False):
        return

    uses_limit = feat.get('uses_limit')
    if not isinstance(uses_limit, int) or uses_limit <= 0:
        return

    from apps.coaches.models import CoachProfile, ColdMessageCreditTransaction
    from apps.coaches.services.credit import add_cold_message_credits

    coach_profile = CoachProfile.objects.filter(user=subscription.user).first()
    if not coach_profile:
        return

    marker = f"[sub:{subscription.id}]"
    already_granted = ColdMessageCreditTransaction.objects.filter(
        credit_wallet__coach=coach_profile,
        transaction_type=ColdMessageCreditTransaction.TransactionType.SUBSCRIPTION_GRANT,
        description__contains=marker,
    ).exists()
    if already_granted:
        return

    add_cold_message_credits(
        coach_profile=coach_profile,
        amount=uses_limit,
        transaction_type=ColdMessageCreditTransaction.TransactionType.SUBSCRIPTION_GRANT,
        description=f"Subscription '{subscription.plan.name}' cold start grant {marker}",
    )
