import datetime
from decimal import Decimal
from typing import Optional, Tuple
from django.db import models, transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.finance.models import Discount, DiscountUsage, Plan


def calculate_discounted_amount(discount: Discount, original_price: Decimal) -> Tuple[Decimal, Decimal]:
    """
    Computes (discount_amount, final_amount) for a given discount and original price.
    """
    original_price = Decimal(str(original_price))

    if discount.discount_type == Discount.DiscountType.FREE:
        discount_amount = original_price
        final_amount = Decimal('0.00')
    elif discount.discount_type == Discount.DiscountType.PERCENTAGE:
        discount_amount = (original_price * (Decimal(str(discount.discount_value)) / Decimal('100.00'))).quantize(Decimal('0.01'))
        discount_amount = min(original_price, discount_amount)
        final_amount = max(Decimal('0.00'), original_price - discount_amount)
    elif discount.discount_type == Discount.DiscountType.AMOUNT:
        discount_amount = min(original_price, Decimal(str(discount.discount_value)))
        final_amount = max(Decimal('0.00'), original_price - discount_amount)
    else:
        discount_amount = Decimal('0.00')
        final_amount = original_price

    return discount_amount, final_amount


def is_discount_valid_for_user_and_plan(
    discount: Discount,
    user,
    plan: Plan,
    now_dt: Optional[datetime.datetime] = None
) -> Tuple[bool, Optional[str]]:
    """
    Validates if a discount is currently active, within date bounds, within use limits,
    and applicable to the given user and plan.
    """
    if not discount.is_active:
        return False, "This discount is currently inactive."

    now_dt = now_dt or timezone.now()

    if discount.start_date and now_dt < discount.start_date:
        return False, "This discount is not yet active."

    if discount.end_date and now_dt > discount.end_date:
        return False, "This discount has expired."

    if discount.max_uses is not None and discount.used_count >= discount.max_uses:
        return False, "This discount has reached its maximum global usage limit."

    # Validate Plan inclusion
    if discount.applicable_plans.exists():
        if not discount.applicable_plans.filter(id=plan.id).exists():
            return False, f"This discount is not applicable to the '{plan.name}' plan."

    # Validate User/Coach assignment
    if discount.assigned_users.exists():
        if not discount.assigned_users.filter(id=user.id).exists():
            return False, "This discount is not assigned to your account."

    # Validate per-user usage limits
    if discount.max_uses_per_user is not None and discount.max_uses_per_user > 0:
        user_usages = DiscountUsage.objects.filter(discount=discount, user=user).count()
        if user_usages >= discount.max_uses_per_user:
            return False, "You have already reached the maximum usage limit for this discount."

    return True, None


def find_eligible_discount(
    user,
    plan: Plan,
    code: Optional[str] = None
) -> Optional[Tuple[Discount, Decimal, Decimal]]:
    """
    Resolves the eligible discount for a user/coach and plan.
    - If code is provided, strictly validates and applies that specific discount.
    - If code is not provided, automatically checks for active discounts assigned to this user/coach
      for this plan and selects the one that provides the highest savings.
    Returns (discount, discount_amount, final_amount) or None.
    """
    now_dt = timezone.now()
    original_price = Decimal(str(plan.price))

    if code and str(code).strip():
        code_clean = str(code).strip()
        discount = Discount.objects.filter(code__iexact=code_clean).first()
        if not discount:
            raise ValidationError({"discount_code": f"Discount code '{code_clean}' does not exist."})

        is_valid, reason = is_discount_valid_for_user_and_plan(discount, user, plan, now_dt)
        if not is_valid:
            raise ValidationError({"discount_code": reason})

        discount_amount, final_amount = calculate_discounted_amount(discount, original_price)
        return discount, discount_amount, final_amount

    # Auto-detection: query discounts assigned to user or global discounts matching plan
    candidate_discounts = Discount.objects.filter(
        is_active=True
    ).filter(
        models.Q(start_date__isnull=True) | models.Q(start_date__lte=now_dt)
    ).filter(
        models.Q(end_date__isnull=True) | models.Q(end_date__gte=now_dt)
    ).filter(
        models.Q(assigned_users=user) | models.Q(assigned_users__isnull=True)
    ).filter(
        models.Q(applicable_plans=plan) | models.Q(applicable_plans__isnull=True)
    ).distinct()

    best_match = None
    best_discount_amount = Decimal('-1.00')
    best_final_amount = original_price

    for discount in candidate_discounts:
        is_valid, _ = is_discount_valid_for_user_and_plan(discount, user, plan, now_dt)
        if not is_valid:
            continue

        d_amount, f_amount = calculate_discounted_amount(discount, original_price)
        if d_amount > best_discount_amount:
            best_discount_amount = d_amount
            best_final_amount = f_amount
            best_match = discount

    if best_match and best_discount_amount > Decimal('0.00'):
        return best_match, best_discount_amount, best_final_amount

    return None


def record_discount_usage(
    discount: Discount,
    user,
    subscription=None,
    original_amount: Decimal = Decimal('0.00'),
    discount_amount: Decimal = Decimal('0.00'),
    final_amount: Decimal = Decimal('0.00')
) -> DiscountUsage:
    """
    Records a discount redemption and atomically increments used_count on the discount.
    """
    with transaction.atomic():
        usage = DiscountUsage.objects.create(
            discount=discount,
            user=user,
            subscription=subscription,
            original_amount=Decimal(str(original_amount)),
            discount_amount=Decimal(str(discount_amount)),
            final_amount=Decimal(str(final_amount))
        )
        Discount.objects.filter(id=discount.id).update(used_count=models.F('used_count') + 1)
        discount.refresh_from_db(fields=['used_count'])
        return usage
