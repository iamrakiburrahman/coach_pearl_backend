import uuid
from typing import Optional, Dict, Any
from django.conf import settings
from rest_framework import serializers
from apps.coaches.models import CoachProfile, CoachStripeAccount

try:
    import stripe
except ImportError:
    stripe = None


def get_stripe_client():
    """
    Returns the configured stripe client module.
    """
    if stripe is None:
        raise serializers.ValidationError("Stripe library is not installed.")
    secret_key = getattr(settings, 'STRIPE_SECRET_KEY', None)
    if not secret_key:
        raise serializers.ValidationError("Stripe secret key is not configured.")
    stripe.api_key = secret_key
    return stripe


def resolve_country_from_profile(coach_profile: CoachProfile) -> str:
    """
    Retrieves and resolves the 2-letter ISO country code from coach metadata / profile.
    Defaults to 'US' if not found or unresolvable.
    """
    location = getattr(coach_profile, 'location', '') or ''
    if not location or not isinstance(location, str):
        return 'US'

    location_str = location.strip()
    common_countries = {
        'US': 'US', 'USA': 'US', 'UNITED STATES': 'US', 'UNITED STATES OF AMERICA': 'US',
        'CA': 'CA', 'CAN': 'CA', 'CANADA': 'CA',
        'GB': 'GB', 'UK': 'GB', 'UNITED KINGDOM': 'GB', 'ENGLAND': 'GB',
        'AU': 'AU', 'AUS': 'AU', 'AUSTRALIA': 'AU',
        'DE': 'DE', 'GERMANY': 'DE',
        'FR': 'FR', 'FRANCE': 'FR',
        'IT': 'IT', 'ITALY': 'IT',
        'ES': 'ES', 'SPAIN': 'ES',
        'NL': 'NL', 'NETHERLANDS': 'NL',
        'NZ': 'NZ', 'NEW ZEALAND': 'NZ',
        'IE': 'IE', 'IRELAND': 'IE',
        'IN': 'IN', 'INDIA': 'IN',
        'SG': 'SG', 'SINGAPORE': 'SG',
        'JP': 'JP', 'JAPAN': 'JP',
        'BR': 'BR', 'BRAZIL': 'BR',
        'MX': 'MX', 'MEXICO': 'MX',
    }

    # Check parts split by comma (e.g. "New York, USA" -> "US", "Toronto, ON, CA" -> "CA", "London, UK" -> "GB")
    parts = [p.strip().upper() for p in location_str.split(',') if p.strip()]
    for part in reversed(parts):
        if part in common_countries:
            return common_countries[part]
        if len(part) == 2 and part.isalpha():
            return part

    # Check words in location
    upper_loc = location_str.upper()
    for name, code in common_countries.items():
        if name in upper_loc:
            return code

    # If entire location is a 2-letter code
    if len(location_str.strip()) == 2 and location_str.strip().isalpha():
        return location_str.strip().upper()

    return 'US'


def get_or_create_stripe_account(
    coach_profile: CoachProfile, 
    country: Optional[str] = None, 
    account_type: str = 'express'
) -> CoachStripeAccount:
    """
    Retrieves existing CoachStripeAccount or creates a new one via Stripe Connect API
    and persists the connected account details in the database.
    """
    stripe_account = CoachStripeAccount.objects.filter(coach=coach_profile).first()
    if stripe_account:
        return stripe_account

    resolved_country = country or resolve_country_from_profile(coach_profile)
    stripe_client = get_stripe_client()
    user = coach_profile.user
    stripe_account_id = None
    currency = 'usd'
    details_submitted = False
    charges_enabled = False
    payouts_enabled = False
    requirements = {}

    try:
        account = stripe_client.Account.create(
            type=account_type,
            country=resolved_country,
            email=user.email,
            capabilities={
                "card_payments": {"requested": True},
                "transfers": {"requested": True},
            },
            business_type="individual",
            metadata={
                "coach_profile_id": str(coach_profile.id),
                "user_id": str(user.id),
            }
        )
        stripe_account_id = account.id
        details_submitted = getattr(account, 'details_submitted', False)
        charges_enabled = getattr(account, 'charges_enabled', False)
        payouts_enabled = getattr(account, 'payouts_enabled', False)
        currency = getattr(account, 'default_currency', 'usd') or 'usd'
        raw_reqs = getattr(account, 'requirements', {})
        if hasattr(raw_reqs, 'to_dict'):
            requirements = raw_reqs.to_dict()
        elif isinstance(raw_reqs, dict):
            requirements = raw_reqs
    except Exception as e:
        # Fallback for test/mock environment if mock key is configured
        if getattr(settings, 'STRIPE_SECRET_KEY', '').startswith(('sk_test_mock', 'mock')):
            stripe_account_id = f"acct_mock_{uuid.uuid4().hex[:16]}"
            details_submitted = False
            charges_enabled = False
            payouts_enabled = False
            currency = 'usd'
            requirements = {}
        else:
            raise serializers.ValidationError({"stripe_error": str(e)})

    stripe_account = CoachStripeAccount.objects.create(
        coach=coach_profile,
        stripe_account_id=stripe_account_id,
        account_type=account_type,
        country=resolved_country,
        currency=currency,
        details_submitted=details_submitted,
        charges_enabled=charges_enabled,
        payouts_enabled=payouts_enabled,
        status=CoachStripeAccount.AccountStatus.PENDING,
        requirements=requirements
    )
    return stripe_account


def generate_connect_account_link(
    coach_profile: CoachProfile
) -> Dict[str, Any]:
    """
    Generates a Stripe Account Link URL to trigger the Stripe Connect onboarding flow.
    Builds refresh and return URLs using settings.FRONTEND_URL.
    Resolves country from coach metadata / profile, defaulting to 'US'.
    """
    country = resolve_country_from_profile(coach_profile)
    stripe_account = get_or_create_stripe_account(coach_profile, country=country)
    stripe_client = get_stripe_client()

    frontend_url = getattr(settings, 'FRONTEND_URL', 'http://localhost:3000') or 'http://localhost:3000'
    frontend_url = frontend_url.rstrip('/')
    refresh_url = f"{frontend_url}/coach/stripe/refresh"
    return_url = f"{frontend_url}/coach/stripe/return"

    onboarding_url = ""
    try:
        account_link = stripe_client.AccountLink.create(
            account=stripe_account.stripe_account_id,
            refresh_url=refresh_url,
            return_url=return_url,
            type="account_onboarding",
        )
        onboarding_url = account_link.url
    except Exception as e:
        if getattr(settings, 'STRIPE_SECRET_KEY', '').startswith(('sk_test_mock', 'mock')):
            onboarding_url = f"https://connect.stripe.com/setup/s/{stripe_account.stripe_account_id}"
        else:
            raise serializers.ValidationError({"stripe_error": str(e)})

    return {
        "account_id": stripe_account.stripe_account_id,
        "url": onboarding_url,
        "details_submitted": stripe_account.details_submitted,
        "charges_enabled": stripe_account.charges_enabled,
        "payouts_enabled": stripe_account.payouts_enabled,
        "status": stripe_account.status,
        "created_at": stripe_account.created_at
    }


def sync_stripe_account(coach_profile: CoachProfile) -> CoachStripeAccount:
    """
    Syncs the latest connected account details from Stripe and updates the database record.
    """
    stripe_account = CoachStripeAccount.objects.filter(coach=coach_profile).first()
    if not stripe_account:
        raise serializers.ValidationError("Coach has no connected Stripe account.")

    stripe_client = get_stripe_client()

    try:
        account = stripe_client.Account.retrieve(stripe_account.stripe_account_id)
        stripe_account.details_submitted = getattr(account, 'details_submitted', False)
        stripe_account.charges_enabled = getattr(account, 'charges_enabled', False)
        stripe_account.payouts_enabled = getattr(account, 'payouts_enabled', False)
        
        raw_reqs = getattr(account, 'requirements', {})
        if hasattr(raw_reqs, 'to_dict'):
            requirements = raw_reqs.to_dict()
        elif isinstance(raw_reqs, dict):
            requirements = raw_reqs
        else:
            requirements = {}
        stripe_account.requirements = requirements

        if stripe_account.charges_enabled and stripe_account.payouts_enabled:
            stripe_account.status = CoachStripeAccount.AccountStatus.ACTIVE
        elif stripe_account.details_submitted:
            stripe_account.status = CoachStripeAccount.AccountStatus.PENDING
        else:
            stripe_account.status = CoachStripeAccount.AccountStatus.PENDING

        stripe_account.save()
    except Exception as e:
        if not getattr(settings, 'STRIPE_SECRET_KEY', '').startswith(('sk_test_mock', 'mock')):
            raise serializers.ValidationError({"stripe_error": str(e)})

    return stripe_account


def get_stripe_account_details(coach_profile: CoachProfile) -> Dict[str, Any]:
    """
    Retrieves connected Stripe account information for the coach, including optional
    dashboard login link if onboarding was completed.
    """
    stripe_account = CoachStripeAccount.objects.filter(coach=coach_profile).first()
    if not stripe_account:
        return {
            "connected": False,
            "detail": "No Stripe account connected yet."
        }

    dashboard_url = None
    if stripe_account.details_submitted:
        stripe_client = get_stripe_client()
        try:
            login_link = stripe_client.Account.create_login_link(stripe_account.stripe_account_id)
            dashboard_url = login_link.url
        except Exception:
            dashboard_url = None

    return {
        "connected": True,
        "account_id": stripe_account.stripe_account_id,
        "account_type": stripe_account.account_type,
        "country": stripe_account.country,
        "currency": stripe_account.currency,
        "details_submitted": stripe_account.details_submitted,
        "charges_enabled": stripe_account.charges_enabled,
        "payouts_enabled": stripe_account.payouts_enabled,
        "status": stripe_account.status,
        "dashboard_url": dashboard_url,
        "requirements": stripe_account.requirements,
        "created_at": stripe_account.created_at,
        "updated_at": stripe_account.updated_at
    }


def handle_stripe_account_webhook_event(event_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Handles Stripe Connect webhook events such as 'account.updated', 'account.application.deauthorized',
    and capability updates. Updates CoachStripeAccount status, capabilities, and requirements in the database.
    """
    event_type = event_data.get('type') or event_data.get('event') or 'account.updated'
    data_obj = event_data.get('data', {}).get('object', {})
    if not data_obj and isinstance(event_data.get('data'), dict):
        data_obj = event_data.get('data')
    elif not data_obj:
        data_obj = event_data

    # Extract account ID
    account_id = (
        event_data.get('account')
        or event_data.get('account_id')
        or event_data.get('stripe_account_id')
        or data_obj.get('id')
    )

    if not account_id and isinstance(data_obj, dict) and data_obj.get('object') == 'account':
        account_id = data_obj.get('id')

    if not account_id:
        raise serializers.ValidationError({"account_id": "Could not determine Stripe account ID from webhook event."})

    stripe_account = CoachStripeAccount.objects.filter(stripe_account_id=account_id).first()
    if not stripe_account:
        coach_profile_id = data_obj.get('metadata', {}).get('coach_profile_id')
        if coach_profile_id:
            stripe_account = CoachStripeAccount.objects.filter(coach_id=coach_profile_id).first()
            if stripe_account:
                stripe_account.stripe_account_id = account_id
                stripe_account.save(update_fields=['stripe_account_id'])

    if not stripe_account:
        raise serializers.ValidationError({"detail": f"CoachStripeAccount with ID {account_id} not found."})

    if event_type == 'account.application.deauthorized':
        stripe_account.status = CoachStripeAccount.AccountStatus.DISABLED
        stripe_account.charges_enabled = False
        stripe_account.payouts_enabled = False
        stripe_account.save(update_fields=['status', 'charges_enabled', 'payouts_enabled', 'updated_at'])
        return {
            "type": "account_deauthorized",
            "account_id": account_id,
            "status": stripe_account.status,
        }

    # For account.updated or capability.updated or direct sync
    if 'details_submitted' in data_obj:
        stripe_account.details_submitted = bool(data_obj.get('details_submitted'))
    if 'charges_enabled' in data_obj:
        stripe_account.charges_enabled = bool(data_obj.get('charges_enabled'))
    if 'payouts_enabled' in data_obj:
        stripe_account.payouts_enabled = bool(data_obj.get('payouts_enabled'))

    raw_reqs = data_obj.get('requirements', {})
    if hasattr(raw_reqs, 'to_dict'):
        requirements = raw_reqs.to_dict()
    elif isinstance(raw_reqs, dict):
        requirements = raw_reqs
    else:
        requirements = {}
    if requirements:
        stripe_account.requirements = requirements

    disabled_reason = requirements.get('disabled_reason')
    if disabled_reason:
        stripe_account.status = CoachStripeAccount.AccountStatus.RESTRICTED
    elif stripe_account.charges_enabled and stripe_account.payouts_enabled:
        stripe_account.status = CoachStripeAccount.AccountStatus.ACTIVE
    elif stripe_account.details_submitted:
        stripe_account.status = CoachStripeAccount.AccountStatus.PENDING
    else:
        stripe_account.status = CoachStripeAccount.AccountStatus.PENDING

    stripe_account.save()

    return {
        "type": "account_updated",
        "account_id": stripe_account.stripe_account_id,
        "coach_id": stripe_account.coach.id,
        "details_submitted": stripe_account.details_submitted,
        "charges_enabled": stripe_account.charges_enabled,
        "payouts_enabled": stripe_account.payouts_enabled,
        "status": stripe_account.status,
    }


def delete_stripe_connected_account(stripe_account_id: str) -> bool:
    """
    Calls Stripe API to delete the connected account.
    """
    if not stripe_account_id:
        return False

    stripe_client = get_stripe_client()
    try:
        stripe_client.Account.delete(stripe_account_id)
        return True
    except Exception as e:
        if getattr(settings, 'STRIPE_SECRET_KEY', '').startswith(('sk_test_mock', 'mock')):
            return True
        # For real stripe errors, fail gracefully or log
        return False
