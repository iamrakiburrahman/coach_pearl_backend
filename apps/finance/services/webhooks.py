import datetime
import uuid
from typing import Optional, Dict, Any
from django.db import models
from django.conf import settings
from django.utils import timezone
from django.shortcuts import get_object_or_404
from rest_framework import serializers
from apps.finance.models import ServicePayment, Subscription
from apps.coaches.services.stripe_connect import handle_stripe_account_webhook_event
from apps.coaches.services.wallet import credit_pending_booking_earning

try:
    import stripe
except ImportError:
    stripe = None


def process_stripe_webhook(
    payload_bytes: bytes,
    sig_header: Optional[str] = None,
    data: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    Main webhook entrypoint. Handles:
    1. Signature-verified Stripe events (when secret and sig_header exist).
    2. Stripe Connect account events (e.g. 'account.updated', 'account.application.deauthorized').
    3. Stripe Checkout / Payment events.
    4. Direct / mock webhook payloads.
    """
    event_data: Dict[str, Any] = {}

    webhook_secret = getattr(settings, 'STRIPE_WEBHOOK_SECRET', None)
    if sig_header and webhook_secret and not webhook_secret.startswith(('whsec_mock', 'mock')) and stripe is not None:
        try:
            event = stripe.Webhook.construct_event(
                payload=payload_bytes,
                sig_header=sig_header,
                secret=webhook_secret
            )
            if hasattr(event, 'to_dict'):
                event_data = event.to_dict()
            elif isinstance(event, dict):
                event_data = event
        except Exception as e:
            raise serializers.ValidationError({"stripe_signature_error": str(e)})
    else:
        event_data = data or {}

    event_type = event_data.get('type') or event_data.get('event') or ''

    # 1. Check if this is a Stripe Connect account event
    is_connect_event = (
        event_type.startswith('account.')
        or event_type.startswith('capability.')
        or event_type.startswith('person.')
        or ('account_id' in event_data and 'transaction_id' not in event_data)
        or ('stripe_account_id' in event_data and 'transaction_id' not in event_data)
    )

    if is_connect_event:
        return handle_stripe_account_webhook_event(event_data)

    # 2. Check SetupIntent succeeded (card setup in WebView / Elements)
    if event_type == 'setup_intent.succeeded':
        data_obj = event_data.get('data', {}).get('object', {})
        customer_id = data_obj.get('customer')
        payment_method_id = data_obj.get('payment_method')
        if customer_id and payment_method_id:
            from apps.finance.models import UserPaymentProfile
            from apps.finance.services.payment_method import attach_and_set_default_card
            profile = UserPaymentProfile.objects.filter(stripe_customer_id=customer_id).select_related('user').first()
            if profile and profile.user:
                attach_and_set_default_card(profile.user, payment_method_id)
                return {
                    "type": "setup_intent",
                    "user_id": str(profile.user_id),
                    "customer_id": customer_id,
                    "payment_method_id": payment_method_id,
                    "status": "SUCCEEDED"
                }

    # 3. Check standard Stripe Checkout / Payment events
    if event_type in ['checkout.session.completed', 'payment_intent.succeeded', 'invoice.payment_succeeded']:
        data_obj = event_data.get('data', {}).get('object', {})
        metadata = data_obj.get('metadata', {}) or {}
        if metadata.get('type') == 'cold_credit_pack' and data_obj.get('id'):
            from apps.coaches.services.credit import fulfill_coach_credit_purchase
            result = fulfill_coach_credit_purchase(data_obj['id'])
            return {"type": "cold_credit_pack", **result}
        transaction_id = (
            data_obj.get('client_reference_id')
            or metadata.get('transaction_id')
            or data_obj.get('id')
        )
        if transaction_id:
            return process_mock_payment_webhook(transaction_id=transaction_id, status='SUCCEEDED')

    if event_type in ['payment_intent.payment_failed', 'invoice.payment_failed']:
        data_obj = event_data.get('data', {}).get('object', {})
        transaction_id = (
            data_obj.get('client_reference_id')
            or data_obj.get('metadata', {}).get('transaction_id')
            or data_obj.get('id')
        )
        if transaction_id:
            return process_mock_payment_webhook(transaction_id=transaction_id, status='FAILED')

    # 4. Direct / legacy mock payment payload (e.g. { "transaction_id": "...", "status": "..." })
    transaction_id = event_data.get('transaction_id')
    status_val = event_data.get('status', 'SUCCEEDED')

    if transaction_id:
        return process_mock_payment_webhook(transaction_id=transaction_id, status=status_val)

    return {
        "received": True,
        "event_type": event_type,
        "detail": "Event received and acknowledged."
    }


def process_mock_payment_webhook(transaction_id: str, status: str):
    """
    Simulates webhook event processing for both ServicePayment (bookings)
    and Subscription (plan purchases).
    """
    status_upper = status.upper()
    if status_upper not in ['SUCCEEDED', 'FAILED', 'PENDING']:
        raise serializers.ValidationError({"status": "Status must be SUCCEEDED, FAILED, or PENDING."})

    # Check if transaction_id belongs to a Subscription
    subscription = Subscription.objects.filter(transaction_id=transaction_id).first()
    if not subscription:
        try:
            val_uuid = uuid.UUID(str(transaction_id))
            subscription = Subscription.objects.filter(id=val_uuid).first()
        except (ValueError, TypeError, AttributeError):
            pass

    if subscription:
        subscription.status = status_upper
        if status_upper == 'SUCCEEDED':
            # Expire previous active subscriptions of the same plan type for this user
            Subscription.objects.filter(
                user=subscription.user,
                plan__type=subscription.plan.type,
                status=Subscription.SubscriptionStatus.ACTIVE
            ).exclude(id=subscription.id).update(status=Subscription.SubscriptionStatus.EXPIRED)

            start_dt = timezone.now()
            subscription.status = Subscription.SubscriptionStatus.ACTIVE
            subscription.starts_at = subscription.starts_at or start_dt
            subscription.ends_at = subscription.ends_at or (start_dt + datetime.timedelta(days=subscription.plan.duration_days))
            subscription.save(update_fields=['status', 'starts_at', 'ends_at'])

            from apps.finance.services.entitlements import grant_subscription_entitlements
            grant_subscription_entitlements(subscription)

            if subscription.discount:
                try:
                    from apps.finance.models import DiscountUsage
                    from apps.finance.services.discount_service import record_discount_usage
                    if not DiscountUsage.objects.filter(subscription=subscription).exists():
                        record_discount_usage(
                            discount=subscription.discount,
                            user=subscription.user,
                            subscription=subscription,
                            original_amount=subscription.plan.price,
                            discount_amount=subscription.discount_amount,
                            final_amount=subscription.final_amount if subscription.final_amount is not None else (subscription.plan.price - subscription.discount_amount)
                        )
                except Exception:
                    pass

            try:
                from apps.dashboard.services.admin_notification_service import create_admin_notification
                from apps.main.models import AdminNotification
                create_admin_notification(
                    title=f"New Subscription: {subscription.plan.name}",
                    message=f"User {subscription.user.email} subscribed to {subscription.plan.name} (${subscription.plan.price}).",
                    notification_type=AdminNotification.NotificationType.PAYMENT,
                    target_id=str(subscription.id),
                    metadata={
                        "subscription_id": str(subscription.id),
                        "user_id": str(subscription.user.id),
                        "plan_name": subscription.plan.name,
                        "amount": str(subscription.plan.price)
                    }
                )
            except Exception:
                pass
        elif status_upper == 'FAILED':
            subscription.status = Subscription.SubscriptionStatus.EXPIRED
            subscription.save(update_fields=['status'])
        else: # PENDING
            subscription.status = Subscription.SubscriptionStatus.PENDING
            subscription.save(update_fields=['status'])
            
        return {
            "type": "subscription",
            "subscription_id": subscription.id,
            "user": subscription.user.id,
            "plan": subscription.plan.id,
            "status": subscription.status,
            "starts_at": subscription.starts_at,
            "ends_at": subscription.ends_at,
            "transaction_id": subscription.transaction_id,
        }

    # Check if transaction_id belongs to a BiddingTicketPurchase (Lottery tickets)
    from apps.coaches.models import BiddingTicketPurchase
    from apps.coaches.services.bidding import complete_lottery_ticket_purchase
    ticket_purchase = BiddingTicketPurchase.objects.filter(transaction_id=transaction_id).first()
    if not ticket_purchase:
        try:
            val_uuid = uuid.UUID(str(transaction_id))
            ticket_purchase = BiddingTicketPurchase.objects.filter(id=val_uuid).first()
        except (ValueError, TypeError, AttributeError):
            pass

    if ticket_purchase:
        fulfilled_purchase = complete_lottery_ticket_purchase(purchase_id_or_tx=str(ticket_purchase.id), status_val=status_upper)
        return {
            "type": "lottery_ticket_purchase",
            "purchase_id": str(fulfilled_purchase.id),
            "bidding_session_id": str(fulfilled_purchase.bidding_session_id),
            "coach_id": str(fulfilled_purchase.coach_id),
            "quantity": fulfilled_purchase.quantity,
            "total_amount": f"{fulfilled_purchase.total_amount:.2f}",
            "status": fulfilled_purchase.status,
            "transaction_id": fulfilled_purchase.transaction_id,
        }

    # Otherwise, check ServicePayment
    payment = ServicePayment.objects.filter(transaction_id=transaction_id).first()
    if not payment:
        try:
            val_uuid = uuid.UUID(str(transaction_id))
            payment = ServicePayment.objects.filter(
                models.Q(id=val_uuid) | models.Q(booking__id=val_uuid)
            ).first()
        except (ValueError, TypeError, AttributeError):
            pass

    if not payment:
        raise serializers.ValidationError({"detail": f"No payment, subscription, or ticket purchase found matching transaction ID '{transaction_id}'."})
    payment.status = status_upper
    booking = payment.booking
    
    if status_upper == 'SUCCEEDED':
        payment.paid_at = timezone.now()
        booking.status = 'CONFIRMED'
        booking.save(update_fields=['status'])
        credit_pending_booking_earning(booking=booking, payment=payment)
        try:
            from apps.chat.services.chat import get_or_create_direct_conversation
            if booking.user_id and booking.coach_id and booking.coach.user_id:
                get_or_create_direct_conversation(booking.user, booking.coach.user)
        except Exception:
            pass
    elif status_upper == 'FAILED':
        booking.status = 'CANCELLED'
        booking.save(update_fields=['status'])
        try:
            from apps.dashboard.services.admin_notification_service import create_admin_notification
            from apps.main.models import AdminNotification
            create_admin_notification(
                title=f"Payment Failed: #{str(payment.id)[:8]}",
                message=f"Payment of ${payment.amount} for booking #{str(payment.booking_id)[:8]} has failed.",
                notification_type=AdminNotification.NotificationType.PAYMENT,
                target_id=str(payment.id),
                metadata={
                    "payment_id": str(payment.id),
                    "booking_id": str(payment.booking_id) if payment.booking_id else None,
                    "amount": str(payment.amount),
                    "user_id": str(payment.user_id) if payment.user_id else None
                }
            )
        except Exception:
            pass
    elif status_upper == 'PENDING':
        booking.status = 'PENDING'
        booking.save(update_fields=['status'])

    payment.save(update_fields=['status', 'paid_at'])
    return {
        "type": "service_payment",
        "id": payment.id,
        "booking": payment.booking.id,
        "user": payment.user.id,
        "coach": payment.coach.id,
        "amount": payment.amount,
        "currency": payment.currency,
        "payment_method": payment.payment_method,
        "transaction_id": payment.transaction_id,
        "status": payment.status,
        "paid_at": payment.paid_at,
    }
