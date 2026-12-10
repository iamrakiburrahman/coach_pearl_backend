from typing import Dict, Any, Optional
from rest_framework import serializers
from apps.finance.models import UserPaymentProfile
from apps.finance.services.stripe_utils import (
    get_stripe,
    is_mock_stripe,
    create_or_get_stripe_customer,
    create_stripe_setup_intent
)


def get_or_create_user_payment_profile(user) -> UserPaymentProfile:
    """
    Retrieves or creates the UserPaymentProfile for a user and ensures Stripe customer ID is set.
    """
    profile, _ = UserPaymentProfile.objects.get_or_create(user=user)
    if not profile.stripe_customer_id or (
        not is_mock_stripe() and profile.stripe_customer_id.startswith('cus_mock_')
    ):
        create_or_get_stripe_customer(user, profile)
    return profile


def initiate_card_setup(user) -> Dict[str, Any]:
    """
    Creates a Stripe SetupIntent for the user to attach or update their credit/debit card.
    """
    profile = get_or_create_user_payment_profile(user)
    setup_intent = create_stripe_setup_intent(profile.stripe_customer_id)
    return {
        "setup_intent_id": setup_intent["id"],
        "client_secret": setup_intent["client_secret"],
        "customer_id": profile.stripe_customer_id
    }


def attach_and_set_default_card(user, payment_method_id: str) -> UserPaymentProfile:
    """
    Attaches a payment method to the customer in Stripe and marks it as default in UserPaymentProfile.
    """
    profile = get_or_create_user_payment_profile(user)
    
    brand = "visa"
    last4 = "4242"
    exp_month = 12
    exp_year = 2028

    if not is_mock_stripe() and not payment_method_id.startswith('pm_mock_'):
        st = get_stripe()
        try:
            # Attach to customer if not already attached
            pm = st.PaymentMethod.retrieve(payment_method_id)
            if pm.customer != profile.stripe_customer_id:
                st.PaymentMethod.attach(payment_method_id, customer=profile.stripe_customer_id)

            # Set as default for invoices / off_session
            st.Customer.modify(
                profile.stripe_customer_id,
                invoice_settings={"default_payment_method": payment_method_id}
            )

            card_info = getattr(pm, 'card', None)
            if card_info:
                brand = getattr(card_info, 'brand', brand)
                last4 = getattr(card_info, 'last4', last4)
                exp_month = getattr(card_info, 'exp_month', exp_month)
                exp_year = getattr(card_info, 'exp_year', exp_year)
        except Exception as e:
            raise serializers.ValidationError({"stripe_error": f"Failed to attach payment method: {str(e)}"})

    profile.default_payment_method_id = payment_method_id
    profile.card_brand = brand
    profile.card_last4 = last4
    profile.card_exp_month = exp_month
    profile.card_exp_year = exp_year
    profile.save(update_fields=[
        'default_payment_method_id',
        'card_brand',
        'card_last4',
        'card_exp_month',
        'card_exp_year',
        'updated_at'
    ])
    return profile


def detach_default_card(user) -> UserPaymentProfile:
    """
    Detaches the user's saved default payment method in Stripe and clears local card metadata.
    """
    profile = get_or_create_user_payment_profile(user)
    pm_id = profile.default_payment_method_id

    if pm_id and not is_mock_stripe() and not pm_id.startswith('pm_mock_'):
        st = get_stripe()
        try:
            st.Customer.modify(
                profile.stripe_customer_id,
                invoice_settings={"default_payment_method": ""}
            )
        except Exception:
            pass
        try:
            st.PaymentMethod.detach(pm_id)
        except Exception:
            pass

    profile.default_payment_method_id = None
    profile.card_brand = None
    profile.card_last4 = None
    profile.card_exp_month = None
    profile.card_exp_year = None
    profile.save(update_fields=[
        'default_payment_method_id',
        'card_brand',
        'card_last4',
        'card_exp_month',
        'card_exp_year',
        'updated_at'
    ])
    return profile


def get_user_payment_details(user) -> Dict[str, Any]:
    """
    Returns the user's saved card summary.
    """
    profile = get_or_create_user_payment_profile(user)
    has_card = bool(profile.default_payment_method_id)
    return {
        "has_payment_method": has_card,
        "customer_id": profile.stripe_customer_id,
        "payment_method_id": profile.default_payment_method_id,
        "brand": profile.card_brand,
        "last4": profile.card_last4,
        "exp_month": profile.card_exp_month,
        "exp_year": profile.card_exp_year,
    }
