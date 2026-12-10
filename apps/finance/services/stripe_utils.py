import uuid
from typing import Optional, Dict, Any
from django.conf import settings
from rest_framework import serializers

try:
    import stripe
except ImportError:
    stripe = None


def get_stripe():
    """
    Returns configured Stripe library instance.
    """
    if stripe is None:
        raise serializers.ValidationError("Stripe library is not installed.")
    secret_key = getattr(settings, 'STRIPE_SECRET_KEY', None)
    if not secret_key:
        raise serializers.ValidationError("STRIPE_SECRET_KEY is not configured.")
    stripe.api_key = secret_key
    return stripe


def is_mock_stripe() -> bool:
    """
    Checks if Stripe is in mock/test mode without live keys.
    """
    secret = getattr(settings, 'STRIPE_SECRET_KEY', '') or ''
    return secret.startswith(('sk_test_mock', 'mock', 'sk_test_placeholder')) or not secret


def sync_pending_payment_intent_authorization(auth_obj, authorized_status: str) -> bool:
    """
    Reconciles a PENDING pre-authorization with Stripe when webhooks are delayed
    or unavailable (e.g. local dev). Promotes to `authorized_status` if Stripe
    reports `requires_capture` or `succeeded`.
    """
    if not auth_obj or getattr(auth_obj, 'status', None) != 'PENDING':
        return False
    pi_id = getattr(auth_obj, 'stripe_payment_intent_id', None) or ''
    if not pi_id or pi_id.startswith('pi_mock_') or is_mock_stripe():
        return False
    try:
        st = get_stripe()
        intent = st.PaymentIntent.retrieve(pi_id)
        intent_status = intent.get('status') if isinstance(intent, dict) else getattr(intent, 'status', None)
        if intent_status in ('requires_capture', 'succeeded'):
            auth_obj.status = authorized_status
            auth_obj.save(update_fields=['status'])
            return True
    except Exception:
        pass
    return False


def create_or_get_stripe_customer(user, payment_profile) -> str:
    """
    Ensures a Stripe customer exists for the user and persists it in UserPaymentProfile.
    Automatically upgrades stale cus_mock_* IDs when real Stripe keys are active.
    """
    existing_id = (payment_profile.stripe_customer_id or '').strip()
    mock_mode = is_mock_stripe()
    if existing_id and (mock_mode or not existing_id.startswith('cus_mock_')):
        return existing_id

    if mock_mode:
        cust_id = f"cus_mock_{user.id.hex[:12]}"
        payment_profile.stripe_customer_id = cust_id
        payment_profile.save(update_fields=['stripe_customer_id', 'updated_at'])
        return cust_id

    st = get_stripe()
    try:
        customer = st.Customer.create(
            email=user.email,
            name=getattr(user, 'username', '') or user.email,
            metadata={"user_id": str(user.id)}
        )
        payment_profile.stripe_customer_id = customer.id
        update_fields = ['stripe_customer_id', 'updated_at']
        if (payment_profile.default_payment_method_id or '').startswith('pm_mock_'):
            payment_profile.default_payment_method_id = ''
            payment_profile.card_brand = ''
            payment_profile.card_last4 = ''
            payment_profile.card_exp_month = None
            payment_profile.card_exp_year = None
            update_fields.extend([
                'default_payment_method_id',
                'card_brand',
                'card_last4',
                'card_exp_month',
                'card_exp_year',
            ])
        payment_profile.save(update_fields=update_fields)
        return customer.id
    except Exception as e:
        raise serializers.ValidationError({"stripe_error": f"Failed to create Stripe customer: {str(e)}"})


def create_stripe_setup_intent(customer_id: str) -> Dict[str, Any]:
    """
    Creates a Stripe SetupIntent for the customer to attach a payment method off-session.
    """
    if is_mock_stripe() or (customer_id and customer_id.startswith('cus_mock_')):
        intent_id = f"seti_mock_{uuid.uuid4().hex[:14]}"
        client_secret = f"{intent_id}_secret_{uuid.uuid4().hex[:10]}"
        return {
            "id": intent_id,
            "client_secret": client_secret,
            "status": "requires_payment_method"
        }

    st = get_stripe()
    try:
        setup_intent = st.SetupIntent.create(
            customer=customer_id,
            payment_method_types=['card'],
            usage='off_session'
        )
        return {
            "id": setup_intent.id,
            "client_secret": setup_intent.client_secret,
            "status": setup_intent.status
        }
    except Exception as e:
        raise serializers.ValidationError({"stripe_error": f"Failed to create SetupIntent: {str(e)}"})


def create_stripe_pre_authorization(
    amount_cents: int,
    customer_id: str,
    payment_method_id: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None,
    description: Optional[str] = None
) -> Dict[str, Any]:
    """
    Creates a pre-authorization hold (capture_method='manual') on the customer's card.
    If payment_method_id is provided, confirms off_session immediately.
    """
    if is_mock_stripe() or (payment_method_id and payment_method_id.startswith('pm_mock_')) or (customer_id and customer_id.startswith('cus_mock_')):
        pi_id = f"pi_mock_{uuid.uuid4().hex[:16]}"
        client_secret = f"{pi_id}_secret_{uuid.uuid4().hex[:10]}"
        return {
            "id": pi_id,
            "client_secret": client_secret,
            "status": "requires_capture" if payment_method_id else "requires_payment_method",
            "amount": amount_cents
        }

    st = get_stripe()
    try:
        kwargs: Dict[str, Any] = {
            "amount": amount_cents,
            "currency": "usd",
            "customer": customer_id,
            "capture_method": "manual",
            "payment_method_options": {
                "card": {
                    "request_incremental_authorization": "if_available",
                }
            },
            "metadata": metadata or {},
            "description": description or "Coach Pearl Pre-Authorization",
        }
        if payment_method_id:
            kwargs["payment_method"] = payment_method_id
            kwargs["confirm"] = True
            kwargs["off_session"] = True

        try:
            pi = st.PaymentIntent.create(**kwargs)
        except Exception as inc_err:
            err_msg = str(inc_err).lower()
            if "not eligible for the requested card features" in err_msg or "request_incremental_authorization" in err_msg:
                kwargs.pop("payment_method_options", None)
                pi = st.PaymentIntent.create(**kwargs)
            else:
                raise
        return {
            "id": pi.id,
            "client_secret": pi.client_secret,
            "status": pi.status,
            "amount": pi.amount
        }
    except Exception as e:
        raise serializers.ValidationError({"stripe_error": f"Pre-authorization failed: {str(e)}"})


def increment_stripe_pre_authorization(
    payment_intent_id: str,
    new_amount_cents: int,
) -> Dict[str, Any]:
    """
    Increases the authorized amount on an existing manual-capture PaymentIntent
    using Stripe Incremental Authorization so multiple usages can be settled
    in a single capture.
    """
    if is_mock_stripe() or payment_intent_id.startswith('pi_mock_'):
        return {
            "id": payment_intent_id,
            "status": "requires_capture",
            "amount": new_amount_cents,
        }

    st = get_stripe()
    try:
        pi = st.PaymentIntent.increment_authorization(
            payment_intent_id,
            amount=new_amount_cents,
        )
        return {
            "id": pi.id,
            "status": pi.status,
            "amount": pi.amount,
        }
    except Exception as e:
        raise serializers.ValidationError({
            "stripe_error": f"Incremental authorization failed: {str(e)}"
        })


def capture_stripe_pre_authorization(payment_intent_id: str, amount_cents: int) -> Dict[str, Any]:
    """
    Captures exact amount on a pre-authorized PaymentIntent.
    Stripe automatically voids/releases the remaining authorized amount.
    """
    if is_mock_stripe() or payment_intent_id.startswith('pi_mock_'):
        return {
            "id": payment_intent_id,
            "status": "succeeded",
            "amount_captured": amount_cents
        }

    st = get_stripe()
    try:
        if amount_cents <= 0:
            # If nothing used, cancel/release the hold entirely
            cancelled = st.PaymentIntent.cancel(payment_intent_id)
            return {
                "id": cancelled.id,
                "status": "canceled",
                "amount_captured": 0
            }

        captured = st.PaymentIntent.capture(
            payment_intent_id,
            amount_to_capture=amount_cents
        )
        return {
            "id": captured.id,
            "status": captured.status,
            "amount_captured": captured.amount_received
        }
    except Exception as e:
        raise serializers.ValidationError({"stripe_error": f"Failed to capture pre-authorization: {str(e)}"})


def cancel_stripe_pre_authorization(payment_intent_id: str) -> Dict[str, Any]:
    """
    Cancels/releases a pre-authorization hold immediately.
    """
    if is_mock_stripe() or payment_intent_id.startswith('pi_mock_'):
        return {
            "id": payment_intent_id,
            "status": "canceled"
        }

    st = get_stripe()
    try:
        cancelled = st.PaymentIntent.cancel(payment_intent_id)
        return {
            "id": cancelled.id,
            "status": cancelled.status
        }
    except Exception as e:
        raise serializers.ValidationError({"stripe_error": f"Failed to cancel authorization: {str(e)}"})
