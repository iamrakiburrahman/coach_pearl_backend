import datetime
import uuid
from decimal import Decimal
from typing import Any, Dict, Optional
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

    return Plan.objects.filter(type=target_type, is_active=True).order_by('price', 'name')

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

def initiate_subscription_checkout(
    user,
    plan_id: str,
    discount_code: Optional[str] = None,
    payment_mode: str = 'checkout_session',
) -> dict:
    """
    Initiates subscription purchase flow for user or coach:
    - Validates plan existence and active status.
    - Validates plan type against user's role.
    - Resolves eligible discount (auto-applied or via code).
    - If 100% free, activates subscription immediately without payment redirect.
    - Supports 'payment_sheet' (native Stripe PaymentIntent client_secret for in-app checkout)
      and 'checkout_session' (Stripe Checkout hosted link).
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

        from apps.finance.services.entitlements import grant_subscription_entitlements
        grant_subscription_entitlements(subscription)

        try:
            from apps.main.services.notification_service import create_user_notification
            create_user_notification(
                user,
                title=f"Subscription Active: {plan.name}",
                body=f"Your {plan.name} plan is now active until {end_dt.strftime('%d %b %Y')}.",
                notif_type="PAYMENT",
            )
        except Exception:
            pass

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
            "client_secret": None,
            "is_free": True
        }

    transaction_id = f"sub_stripe_session_{uuid.uuid4()}"
    client_secret = None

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

    payment_link: Optional[str] = f"https://checkout.stripe.com/pay/{transaction_id}"

    if payment_mode == 'payment_sheet':
        from apps.finance.services.payment_method import get_or_create_user_payment_profile
        from apps.finance.services.stripe_utils import get_stripe, is_mock_stripe

        profile = get_or_create_user_payment_profile(user)
        payment_link = None
        if is_mock_stripe() or (profile.stripe_customer_id or '').startswith('cus_mock_'):
            transaction_id = f"pi_mock_sub_{uuid.uuid4().hex[:16]}"
            client_secret = f"{transaction_id}_secret_{uuid.uuid4().hex[:10]}"
            subscription.transaction_id = transaction_id
            subscription.save(update_fields=['transaction_id'])
        else:
            st = get_stripe()
            try:
                pi = st.PaymentIntent.create(
                    amount=int(final_amount * 100),
                    currency=plan.currency.lower(),
                    customer=profile.stripe_customer_id,
                    automatic_payment_methods={'enabled': True},
                    description=f"Subscription Plan: {plan.name}",
                    metadata={
                        'subscription_id': str(subscription.id),
                        'user_id': str(user.id),
                        'plan_id': str(plan.id),
                        'transaction_id': transaction_id,
                        'discount_id': str(discount_obj.id) if discount_obj else '',
                        'discount_amount': str(discount_amount),
                        'final_amount': str(final_amount),
                        'type': 'subscription',
                    },
                )
                transaction_id = pi.id
                client_secret = pi.client_secret
                subscription.transaction_id = transaction_id
                subscription.save(update_fields=['transaction_id'])
            except Exception as e:
                raise ValidationError({"stripe_error": str(e)})
    else:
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
        "client_secret": client_secret,
        "is_free": False
    }


def confirm_subscription_payment(user, subscription_id: Optional[str] = None) -> Subscription:
    """
    Verifies a PENDING subscription directly with Stripe (PaymentIntent or Checkout Session)
    and activates it immediately once Stripe confirms payment succeeded.
    Useful when in-app PaymentSheet completes before an async webhook arrives.
    """
    if subscription_id:
        subscription = get_object_or_404(Subscription, id=subscription_id, user=user)
    else:
        subscription = (
            Subscription.objects.filter(user=user)
            .order_by('-created_at')
            .first()
        )
        if not subscription:
            raise ValidationError({"detail": "No subscription found to confirm."})

    if subscription.status == Subscription.SubscriptionStatus.ACTIVE:
        from apps.finance.services.entitlements import grant_subscription_entitlements
        grant_subscription_entitlements(subscription)
        return subscription

    if subscription.status != Subscription.SubscriptionStatus.PENDING:
        return subscription

    tx_id = (subscription.transaction_id or '').strip()
    if not tx_id:
        return subscription

    from apps.finance.services.stripe_utils import get_stripe, is_mock_stripe
    from apps.finance.services.webhooks import process_mock_payment_webhook

    paid = False
    if is_mock_stripe() or tx_id.startswith(('pi_mock_', 'sub_mock_')):
        paid = True
    else:
        st = get_stripe()
        try:
            if tx_id.startswith('pi_'):
                pi = st.PaymentIntent.retrieve(tx_id)
                paid = getattr(pi, 'status', None) == 'succeeded'
            elif tx_id.startswith('cs_'):
                cs = st.checkout.Session.retrieve(tx_id)
                paid = getattr(cs, 'payment_status', None) == 'paid'
        except Exception as e:
            raise ValidationError({"stripe_error": f"Unable to verify subscription payment: {str(e)}"})

    if paid:
        process_mock_payment_webhook(transaction_id=tx_id, status='SUCCEEDED')
        subscription.refresh_from_db()

    return subscription


def _verify_apple_receipt(
    receipt_data: str,
    shared_secret: str,
    *,
    expected_bundle_id: str = '',
    expected_product_id: str = '',
) -> None:
    """Validates an Apple App Store base64 receipt using Apple's verifyReceipt API."""
    import json
    import urllib.request

    payload = json.dumps({
        'receipt-data': receipt_data,
        'password': shared_secret,
        'exclude-old-transactions': True,
    }).encode('utf-8')

    for url in (
        'https://buy.itunes.apple.com/verifyReceipt',
        'https://sandbox.itunes.apple.com/verifyReceipt',
    ):
        req = urllib.request.Request(
            url,
            data=payload,
            headers={'Content-Type': 'application/json'},
            method='POST',
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            body = json.loads(resp.read().decode('utf-8'))
        code = body.get('status')
        if code == 21007:
            continue
        if code != 0:
            raise ValidationError({'receipt_data': f'Apple App Store receipt validation failed (status {code}).'})

        receipt_obj = body.get('receipt') or {}
        if expected_bundle_id:
            actual_bundle = (receipt_obj.get('bundle_id') or '').strip()
            if actual_bundle and actual_bundle != expected_bundle_id:
                raise ValidationError({'receipt_data': 'Receipt bundle ID does not match this app.'})

        if expected_product_id:
            entries = (body.get('latest_receipt_info') or []) + (receipt_obj.get('in_app') or [])
            if entries and not any((item.get('product_id') or '').strip() == expected_product_id for item in entries):
                raise ValidationError({'product_id': 'Purchased product was not found in the Apple receipt.'})
        return

    raise ValidationError({'receipt_data': 'Unable to validate Apple App Store receipt.'})


def _load_google_service_account(raw_or_path: str) -> Dict[str, Any]:
    import json
    import os

    val = (raw_or_path or '').strip()
    if not val:
        raise ValidationError({'purchase_token': 'Google Play service account credentials are not configured.'})
    if val.startswith('{'):
        return json.loads(val)
    if os.path.isfile(val):
        with open(val, 'r', encoding='utf-8') as fh:
            return json.load(fh)
    raise ValidationError({'purchase_token': 'GOOGLE_PLAY_SERVICE_ACCOUNT_JSON file was not found.'})


def _verify_google_play_subscription(
    *,
    purchase_token: str,
    product_id: str,
    package_name: str,
    service_account_raw: str,
) -> None:
    """
    Validates and acknowledges a Google Play subscription purchase via the
    Google Play Developer API (androidpublisher v3) using a Service Account JWT.
    """
    import json
    import time
    import urllib.parse
    import urllib.request
    import jwt

    sa = _load_google_service_account(service_account_raw)
    client_email = sa.get('client_email')
    private_key = sa.get('private_key')
    token_uri = sa.get('token_uri') or 'https://oauth2.googleapis.com/token'
    if not client_email or not private_key:
        raise ValidationError({'purchase_token': 'Invalid Google Play service account JSON credentials.'})

    now_sec = int(time.time())
    assertion = jwt.encode(
        {
            'iss': client_email,
            'scope': 'https://www.googleapis.com/auth/androidpublisher',
            'aud': token_uri,
            'iat': now_sec,
            'exp': now_sec + 300,
        },
        private_key,
        algorithm='RS256',
    )

    form_data = urllib.parse.urlencode({
        'grant_type': 'urn:ietf:params:oauth:grant-type:jwt-bearer',
        'assertion': assertion,
    }).encode('utf-8')
    token_req = urllib.request.Request(
        token_uri,
        data=form_data,
        headers={'Content-Type': 'application/x-www-form-urlencoded'},
        method='POST',
    )
    try:
        with urllib.request.urlopen(token_req, timeout=10) as resp:
            access_token = json.loads(resp.read().decode('utf-8')).get('access_token')
    except Exception as exc:
        raise ValidationError({'purchase_token': f'Google OAuth token exchange failed: {exc}'})

    if not access_token:
        raise ValidationError({'purchase_token': 'Unable to authenticate with Google Play Developer API.'})

    base_url = (
        f"https://androidpublisher.googleapis.com/androidpublisher/v3/applications/"
        f"{urllib.parse.quote(package_name)}/purchases/subscriptions/"
        f"{urllib.parse.quote(product_id)}/tokens/{urllib.parse.quote(purchase_token)}"
    )
    verify_req = urllib.request.Request(
        base_url,
        headers={'Authorization': f'Bearer {access_token}'},
        method='GET',
    )
    try:
        with urllib.request.urlopen(verify_req, timeout=10) as resp:
            sub_data = json.loads(resp.read().decode('utf-8'))
    except Exception as exc:
        raise ValidationError({'purchase_token': f'Google Play subscription validation failed: {exc}'})

    expiry_ms = int(sub_data.get('expiryTimeMillis') or 0)
    if expiry_ms and expiry_ms < int(time.time() * 1000):
        raise ValidationError({'purchase_token': 'Google Play subscription has already expired.'})

    payment_state = sub_data.get('paymentState')
    if payment_state == 0:
        raise ValidationError({'purchase_token': 'Google Play subscription payment is still pending.'})

    if sub_data.get('acknowledgementState') == 0:
        ack_req = urllib.request.Request(
            f"{base_url}:acknowledge",
            data=b'{}',
            headers={
                'Authorization': f'Bearer {access_token}',
                'Content-Type': 'application/json',
            },
            method='POST',
        )
        try:
            with urllib.request.urlopen(ack_req, timeout=10):
                pass
        except Exception:
            pass


def verify_iap_subscription_purchase(
    *,
    user,
    platform: str,
    product_id: str,
    plan_id: Optional[str] = None,
    transaction_id: str = '',
    purchase_token: str = '',
    receipt_data: str = '',
    discount_code: Optional[str] = None,
) -> Subscription:
    """
    Verifies and activates an Apple App Store (`ios`) or Google Play (`android`)
    in-app subscription purchase idempotently.
    """
    import hashlib
    from django.db import transaction as db_transaction

    platform_clean = platform.strip().lower()
    product_clean = product_id.strip()
    expected_type = get_user_plan_type(user)

    if plan_id:
        plan = get_object_or_404(Plan, id=plan_id, is_active=True)
    else:
        candidates = Plan.objects.filter(type=expected_type, is_active=True)
        plan = next(
            (
                cand for cand in candidates
                if isinstance(cand.product_ids, dict)
                and (cand.product_ids.get(platform_clean) or '').strip() == product_clean
            ),
            None,
        )
        if not plan:
            raise ValidationError({
                'product_id': f"No active {expected_type} plan matched store product '{product_clean}' for {platform_clean}."
            })

    if plan.type != expected_type:
        raise ValidationError({
            'detail': f"This plan type ({plan.type}) is not eligible for your role ({user.role or 'user'})."
        })

    configured_pid = (
        (plan.product_ids or {}).get(platform_clean, '')
        if isinstance(plan.product_ids, dict) else ''
    )
    if configured_pid and configured_pid.strip() != product_clean:
        raise ValidationError({
            'product_id': f"Store product '{product_clean}' does not match plan product '{configured_pid}'."
        })

    raw_ref = (transaction_id or '').strip() or (purchase_token or '').strip()
    if not raw_ref:
        raw_ref = hashlib.sha256(receipt_data.strip().encode('utf-8')).hexdigest()[:32]
    tx_ref = f"iap_{platform_clean}_{raw_ref}"[:250]

    existing = Subscription.objects.filter(transaction_id=tx_ref).select_related('plan').first()
    if existing:
        if existing.user_id != user.id:
            raise ValidationError({'detail': 'This store transaction is already linked to another account.'})
        if existing.status == Subscription.SubscriptionStatus.ACTIVE:
            from apps.finance.services.entitlements import grant_subscription_entitlements
            grant_subscription_entitlements(existing)
        return existing

    apple_secret = (getattr(settings, 'APPLE_IAP_SHARED_SECRET', '') or '').strip()
    apple_bundle = (getattr(settings, 'APPLE_IAP_BUNDLE_ID', '') or '').strip()
    if platform_clean == 'ios' and apple_secret and receipt_data.strip():
        _verify_apple_receipt(
            receipt_data.strip(),
            apple_secret,
            expected_bundle_id=apple_bundle,
            expected_product_id=product_clean,
        )

    google_sa = (getattr(settings, 'GOOGLE_PLAY_SERVICE_ACCOUNT_JSON', '') or '').strip()
    google_pkg = (getattr(settings, 'GOOGLE_PLAY_PACKAGE_NAME', '') or '').strip()
    if platform_clean == 'android' and google_sa and google_pkg and purchase_token.strip():
        _verify_google_play_subscription(
            purchase_token=purchase_token.strip(),
            product_id=product_clean,
            package_name=google_pkg,
            service_account_raw=google_sa,
        )

    discount_obj = None
    discount_amount = Decimal('0.00')
    final_amount = Decimal(str(plan.price))
    try:
        eligible = find_eligible_discount(user=user, plan=plan, code=discount_code)
        if eligible:
            discount_obj, discount_amount, final_amount = eligible
    except ValidationError:
        pass

    with db_transaction.atomic():
        Subscription.objects.filter(
            user=user,
            plan__type=plan.type,
            status=Subscription.SubscriptionStatus.ACTIVE,
        ).update(status=Subscription.SubscriptionStatus.EXPIRED)

        start_dt = timezone.now()
        end_dt = start_dt + datetime.timedelta(days=plan.duration_days)
        subscription = Subscription.objects.create(
            user=user,
            plan=plan,
            status=Subscription.SubscriptionStatus.ACTIVE,
            transaction_id=tx_ref,
            discount=discount_obj,
            discount_amount=discount_amount,
            final_amount=final_amount,
            starts_at=start_dt,
            ends_at=end_dt,
            auto_renew=True,
        )

        if discount_obj:
            record_discount_usage(
                discount=discount_obj,
                user=user,
                subscription=subscription,
                original_amount=plan.price,
                discount_amount=discount_amount,
                final_amount=final_amount,
            )

        from apps.finance.services.entitlements import grant_subscription_entitlements
        grant_subscription_entitlements(subscription)

    try:
        from apps.main.services.notification_service import create_user_notification
        create_user_notification(
            user,
            title=f"Subscription Active: {plan.name}",
            body=f"Your {plan.name} plan is now active until {end_dt.strftime('%d %b %Y')}.",
            notif_type="PAYMENT",
        )
    except Exception:
        pass

    try:
        from apps.dashboard.services.admin_notification_service import create_admin_notification
        from apps.main.models import AdminNotification
        create_admin_notification(
            title=f"New In-App Subscription: {plan.name}",
            message=f"User {user.email} subscribed to {plan.name} via {platform_clean.upper()} In-App Purchase.",
            notification_type=AdminNotification.NotificationType.PAYMENT,
            target_id=str(subscription.id),
            metadata={
                "subscription_id": str(subscription.id),
                "user_id": str(user.id),
                "plan_name": plan.name,
                "platform": platform_clean,
                "product_id": product_clean,
            },
        )
    except Exception:
        pass

    return subscription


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
