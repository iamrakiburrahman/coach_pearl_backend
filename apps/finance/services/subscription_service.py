import datetime
import uuid
from decimal import Decimal
from typing import Optional
from django.conf import settings
from django.utils import timezone
from django.shortcuts import get_object_or_404
from django.db.models import QuerySet
from rest_framework.exceptions import ValidationError

from apps.finance.models import Plan, Subscription
from apps.finance.services.discount_service import find_eligible_discount, record_discount_usage

def get_user_plan_type(user) -> str:
    """
    Determines Plan.PlanType ('USER' or 'COACH') based on user's role.
    """
    role = getattr(user, 'role', 'user')
    if role and role.lower() == 'coach':
        return Plan.PlanType.COACH
    return Plan.PlanType.USER

def list_active_plans_for_user(user, plan_type: Optional[str] = None) -> QuerySet[Plan]:
    """
    Lists active subscription plans available for a user or coach.
    """
    if plan_type:
        target_type = plan_type.upper()
        if target_type not in Plan.PlanType.values:
            raise ValidationError({"detail": f"Invalid plan type '{plan_type}'."})
    else:
        target_type = get_user_plan_type(user)

    return Plan.objects.filter(type=target_type, is_active=True)

def get_current_active_subscription(user) -> Optional[Subscription]:
    """
    Retrieves the currently active subscription for a user/coach.
    Automatically marks expired subscriptions if ends_at is in the past.
    """
    now_dt = timezone.now()
    subscriptions = Subscription.objects.filter(user=user, status=Subscription.SubscriptionStatus.ACTIVE)
    
    for sub in subscriptions:
        if sub.ends_at and sub.ends_at <= now_dt:
            sub.status = Subscription.SubscriptionStatus.EXPIRED
            sub.save(update_fields=['status'])
        else:
            return sub
            
    return None

def initiate_subscription_checkout(user, plan_id: str, discount_code: Optional[str] = None) -> dict:
    """
    Initiates subscription purchase flow for user or coach:
    - Validates plan existence and active status.
    - Validates plan type against user's role.
    - Resolves eligible discount (auto-applied or via code).
    - If 100% free, activates subscription immediately without payment redirect.
    - Creates a PENDING Subscription record and generates Stripe Checkout session for discounted amount.
    - Returns payment link and checkout session details.
    """
    plan = get_object_or_404(Plan, id=plan_id, is_active=True)
    expected_type = get_user_plan_type(user)

    if plan.type != expected_type:
        raise ValidationError({"detail": f"This plan type ({plan.type}) is not eligible for your role ({user.role or 'user'})."})

    current_sub = get_current_active_subscription(user)
    if current_sub and current_sub.plan == plan:
        raise ValidationError({"detail": "You already have an active subscription for this plan."})

    # Resolve discount
    eligible = find_eligible_discount(user=user, plan=plan, code=discount_code)
    discount_obj = None
    discount_amount = Decimal('0.00')
    final_amount = Decimal(str(plan.price))

    if eligible:
        discount_obj, discount_amount, final_amount = eligible

    # If completely free (100% discount or 0.00 final amount), activate immediately!
    if final_amount == Decimal('0.00'):
        # Expire previous active subscriptions of the same plan type for this user
        Subscription.objects.filter(
            user=user,
            plan__type=plan.type,
            status=Subscription.SubscriptionStatus.ACTIVE
        ).update(status=Subscription.SubscriptionStatus.EXPIRED)

        start_dt = timezone.now()
        end_dt = start_dt + datetime.timedelta(days=plan.duration_days)
        tx_id = f"sub_free_{uuid.uuid4().hex}"

        subscription = Subscription.objects.create(
            user=user,
            plan=plan,
            status=Subscription.SubscriptionStatus.ACTIVE,
            transaction_id=tx_id,
            discount=discount_obj,
            discount_amount=discount_amount,
            final_amount=final_amount,
            starts_at=start_dt,
            ends_at=end_dt,
            auto_renew=False
        )

        if discount_obj:
            record_discount_usage(
                discount=discount_obj,
                user=user,
                subscription=subscription,
                original_amount=plan.price,
                discount_amount=discount_amount,
                final_amount=final_amount
            )

        try:
            from apps.dashboard.services.admin_notification_service import create_admin_notification
            from apps.main.models import AdminNotification
            discount_name = discount_obj.name if discount_obj else "Free Promotion"
            discount_id_str = str(discount_obj.id) if discount_obj else ""
            create_admin_notification(
                title=f"New Free Subscription: {plan.name}",
                message=f"User {user.email} subscribed to {plan.name} for free via discount '{discount_name}'.",
                notification_type=AdminNotification.NotificationType.PAYMENT,
                target_id=str(subscription.id),
                metadata={
                    "subscription_id": str(subscription.id),
                    "user_id": str(user.id),
                    "plan_name": plan.name,
                    "amount": "0.00",
                    "discount_id": discount_id_str
                }
            )
        except Exception:
            pass

        return {
            "subscription_id": subscription.id,
            "plan_id": plan.id,
            "plan_name": plan.name,
            "original_amount": plan.price,
            "discount_amount": discount_amount,
            "final_amount": final_amount,
            "amount": final_amount,
            "currency": plan.currency,
            "transaction_id": tx_id,
            "payment_status": subscription.status,
            "payment_link": None,
            "is_free": True
        }

    transaction_id = f"sub_stripe_session_{uuid.uuid4()}"

    subscription = Subscription.objects.create(
        user=user,
        plan=plan,
        status=Subscription.SubscriptionStatus.PENDING,
        transaction_id=transaction_id,
        discount=discount_obj,
        discount_amount=discount_amount,
        final_amount=final_amount,
        auto_renew=True
    )

    frontend_url = getattr(settings, 'FRONTEND_URL', 'http://localhost:3000') or 'http://localhost:3000'
    frontend_url = frontend_url.rstrip('/')

    payment_link = f"https://checkout.stripe.com/pay/{transaction_id}"

    product_desc = f"Billing Cycle: {plan.billing_cycle}, Duration: {plan.duration_days} days"
    if discount_obj:
        product_desc += f" (Discount: -${discount_amount})"

    from apps.coaches.services.stripe_connect import get_stripe_client
    try:
        stripe_client = get_stripe_client()
        checkout_session = stripe_client.checkout.Session.create(
            payment_method_types=['card'],
            mode='payment',
            line_items=[{
                'price_data': {
                    'currency': plan.currency.lower(),
                    'product_data': {
                        'name': f"Subscription Plan: {plan.name}",
                        'description': product_desc
                    },
                    'unit_amount': int(final_amount * 100),
                },
                'quantity': 1,
            }],
            customer_email=user.email,
            client_reference_id=str(subscription.id),
            metadata={
                'subscription_id': str(subscription.id),
                'user_id': str(user.id),
                'plan_id': str(plan.id),
                'transaction_id': transaction_id,
                'discount_id': str(discount_obj.id) if discount_obj else '',
                'discount_amount': str(discount_amount),
                'final_amount': str(final_amount),
                'type': 'subscription'
            },
            success_url=f"{frontend_url}/user/subscriptions/success?session_id={{CHECKOUT_SESSION_ID}}&subscription_id={subscription.id}",
            cancel_url=f"{frontend_url}/user/subscriptions/cancel?subscription_id={subscription.id}",
        )
        transaction_id = checkout_session.id
        payment_link = checkout_session.url or payment_link
        subscription.transaction_id = transaction_id
        subscription.save(update_fields=['transaction_id'])
    except Exception as e:
        if getattr(settings, 'STRIPE_SECRET_KEY', '').startswith(('sk_test_mock', 'mock')):
            transaction_id = f"sub_mock_{uuid.uuid4().hex}"
            payment_link = f"https://checkout.stripe.com/pay/{transaction_id}"
            subscription.transaction_id = transaction_id
            subscription.save(update_fields=['transaction_id'])
        else:
            raise ValidationError({"stripe_error": str(e)})

    return {
        "subscription_id": subscription.id,
        "plan_id": plan.id,
        "plan_name": plan.name,
        "original_amount": plan.price,
        "discount_amount": discount_amount,
        "final_amount": final_amount,
        "amount": final_amount,
        "currency": plan.currency,
        "transaction_id": transaction_id,
        "payment_status": subscription.status,
        "payment_link": payment_link,
        "is_free": False
    }

def cancel_active_subscription(user, subscription_id: Optional[str] = None) -> Subscription:
    """
    Cancels an active subscription for the user/coach.
    """
    if subscription_id:
        subscription = get_object_or_404(
            Subscription, 
            id=subscription_id, 
            user=user, 
            status=Subscription.SubscriptionStatus.ACTIVE
        )
    else:
        subscription = get_current_active_subscription(user)
        if not subscription:
            raise ValidationError({"detail": "No active subscription found to cancel."})

    subscription.auto_renew = False
    subscription.status = Subscription.SubscriptionStatus.CANCELLED
    subscription.save(update_fields=['auto_renew', 'status'])
    return subscription
