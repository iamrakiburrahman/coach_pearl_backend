from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APITestCase
from rest_framework import status
import datetime
from decimal import Decimal
from unittest.mock import MagicMock, patch
from django.utils.timezone import now

from apps.coaches.models import CoachProfile, Service, Schedule, BookingSession, CoachStripeAccount
from apps.finance.models import ServicePayment, Plan, Subscription, Discount, DiscountUsage

User = get_user_model()

class FinanceWebhookAPITest(APITestCase):
    def setUp(self):
        # Create users
        self.coach_user = User.objects.create_user(
            email="coach@example.com",
            password="password123",
            role="coach"
        )
        self.coach_profile = CoachProfile.objects.create(
            user=self.coach_user,
            name="Coach Pearl"
        )
        self.normal_user = User.objects.create_user(
            email="user@example.com",
            password="password123",
            role="user"
        )

        # Setup service, schedule, booking and payment
        self.service = Service.objects.create(
            coach=self.coach_profile,
            title="Session 1",
            duration=30,
            price=50.00
        )
        self.schedule = Schedule.objects.create(
            coach=self.coach_profile,
            title="Booking Schedule",
            start_time=now(),
            end_time=now() + datetime.timedelta(minutes=30)
        )
        self.booking = BookingSession.objects.create(
            coach=self.coach_profile,
            user=self.normal_user,
            service=self.service,
            schedule=self.schedule,
            status='PENDING'
        )
        self.payment = ServicePayment.objects.create(
            booking=self.booking,
            user=self.normal_user,
            coach=self.coach_profile,
            amount=50.00,
            currency='USD',
            payment_method='stripe',
            transaction_id="stripe_session_test_123",
            status='PENDING',
            paid_at=None
        )

        self.webhook_url = reverse('mock-payment-webhook')

    def test_webhook_payment_succeeded(self):
        payload = {
            'transaction_id': 'stripe_session_test_123',
            'status': 'succeeded'
        }
        response = self.client.post(self.webhook_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.payment.refresh_from_db()
        self.assertEqual(self.payment.status, "SUCCEEDED")
        self.assertIsNotNone(self.payment.paid_at)

        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, "CONFIRMED")

        # Verify coach wallet pending balance and commission
        wallet = self.coach_profile.wallet
        # Default commission is 0.00% unless set; let's test with 50.00 amount -> pending 50.00
        self.assertEqual(wallet.pending_balance, 50.00)
        self.assertEqual(wallet.withdrawable_balance, 0.00)

        # Verify transaction
        tx = wallet.transactions.first()
        self.assertIsNotNone(tx)
        self.assertEqual(tx.transaction_type, "SESSION_PENDING_CREDIT")
        self.assertEqual(tx.amount, 50.00)

    def test_webhook_payment_with_commission_deduction(self):
        from decimal import Decimal
        from apps.main.models import SiteSetting

        # Set commission to 20%
        site_setting = SiteSetting.get_settings()
        site_setting.session_commision = Decimal('20.00')
        site_setting.save()

        payload = {
            'transaction_id': 'stripe_session_test_123',
            'status': 'succeeded'
        }
        response = self.client.post(self.webhook_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        wallet = self.coach_profile.wallet
        # $50 - 20% ($10) = $40 net
        self.assertEqual(wallet.pending_balance, Decimal('40.00'))
        self.assertEqual(wallet.withdrawable_balance, Decimal('0.00'))

        tx = wallet.transactions.first()
        self.assertEqual(tx.transaction_type, "SESSION_PENDING_CREDIT")
        self.assertEqual(tx.gross_amount, Decimal('50.00'))
        self.assertEqual(tx.commission_rate, Decimal('20.00'))
        self.assertEqual(tx.commission_amount, Decimal('10.00'))
        self.assertEqual(tx.amount, Decimal('40.00'))

    def test_webhook_payment_failed(self):
        payload = {
            'transaction_id': 'stripe_session_test_123',
            'status': 'failed'
        }
        response = self.client.post(self.webhook_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.payment.refresh_from_db()
        self.assertEqual(self.payment.status, "FAILED")

        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, "CANCELLED")

    def test_webhook_account_updated_activates_stripe_account(self):
        stripe_account = CoachStripeAccount.objects.create(
            coach=self.coach_profile,
            stripe_account_id="acct_connect_hook_123",
            details_submitted=False,
            charges_enabled=False,
            payouts_enabled=False,
            status=CoachStripeAccount.AccountStatus.PENDING
        )

        payload = {
            "type": "account.updated",
            "data": {
                "object": {
                    "id": "acct_connect_hook_123",
                    "object": "account",
                    "details_submitted": True,
                    "charges_enabled": True,
                    "payouts_enabled": True,
                    "requirements": {}
                }
            }
        }
        response = self.client.post(self.webhook_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['type'], "account_updated")
        self.assertEqual(response.data['status'], "active")

        stripe_account.refresh_from_db()
        self.assertTrue(stripe_account.details_submitted)
        self.assertTrue(stripe_account.charges_enabled)
        self.assertTrue(stripe_account.payouts_enabled)
        self.assertEqual(stripe_account.status, CoachStripeAccount.AccountStatus.ACTIVE)

    def test_webhook_account_deauthorized_disables_stripe_account(self):
        stripe_account = CoachStripeAccount.objects.create(
            coach=self.coach_profile,
            stripe_account_id="acct_deauth_456",
            details_submitted=True,
            charges_enabled=True,
            payouts_enabled=True,
            status=CoachStripeAccount.AccountStatus.ACTIVE
        )

        payload = {
            "type": "account.application.deauthorized",
            "account": "acct_deauth_456"
        }
        response = self.client.post(self.webhook_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['type'], "account_deauthorized")
        self.assertEqual(response.data['status'], "disabled")

        stripe_account.refresh_from_db()
        self.assertFalse(stripe_account.charges_enabled)
        self.assertFalse(stripe_account.payouts_enabled)
        self.assertEqual(stripe_account.status, CoachStripeAccount.AccountStatus.DISABLED)


class SubscriptionFlowAPITest(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="user_sub@example.com",
            password="password123",
            role="user"
        )
        self.coach_user = User.objects.create_user(
            email="coach_sub@example.com",
            password="password123",
            role="coach"
        )

        self.user_plan = Plan.objects.create(
            name="User Premium Plan",
            price=29.99,
            currency="USD",
            type=Plan.PlanType.USER,
            duration_days=30,
            features=[
                {"feature_name": "Unlimited Chat", "name": "Unlimited Chat", "uses_limit": None, "is_active": True},
                {"feature_name": "Daily Wisdom", "name": "Daily Wisdom", "uses_limit": None, "is_active": True}
            ],
            is_active=True,
            billing_cycle=Plan.BillingCycle.MONTHLY
        )

        self.coach_plan = Plan.objects.create(
            name="Coach Pro Plan",
            price=99.99,
            currency="USD",
            type=Plan.PlanType.COACH,
            duration_days=365,
            features=[
                {"feature_name": "Priority Support", "name": "Priority Support", "uses_limit": None, "is_active": True},
                {"feature_name": "Unlimited Clients", "name": "Unlimited Clients", "uses_limit": None, "is_active": True}
            ],
            is_active=True,
            billing_cycle=Plan.BillingCycle.YEARLY
        )

        self.plans_url = reverse('finance-plans-list')
        self.checkout_url = reverse('subscription-checkout')
        self.current_sub_url = reverse('current-subscription')
        self.cancel_sub_url = reverse('subscription-cancel')
        self.webhook_url = reverse('mock-payment-webhook')

    def test_list_plans_for_user(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.plans_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results'] if 'results' in response.data else response.data), 1)
        plan_name = response.data['results'][0]['name'] if 'results' in response.data else response.data[0]['name']
        self.assertEqual(plan_name, "User Premium Plan")

    def test_list_plans_for_coach(self):
        self.client.force_authenticate(user=self.coach_user)
        response = self.client.get(self.plans_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        plan_name = response.data['results'][0]['name'] if 'results' in response.data else response.data[0]['name']
        self.assertEqual(plan_name, "Coach Pro Plan")

    def test_subscription_checkout_user_success(self):
        self.client.force_authenticate(user=self.user)
        payload = {"plan_id": str(self.user_plan.id)}
        response = self.client.post(self.checkout_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIn("payment_link", response.data)
        self.assertIn("transaction_id", response.data)

        # Check pending subscription created
        sub = Subscription.objects.get(id=response.data["subscription_id"])
        self.assertEqual(sub.status, Subscription.SubscriptionStatus.PENDING)
        self.assertEqual(sub.user, self.user)

    def test_subscription_checkout_mismatched_role_fails(self):
        self.client.force_authenticate(user=self.user)
        # Try to buy a coach plan as a normal user
        payload = {"plan_id": str(self.coach_plan.id)}
        response = self.client.post(self.checkout_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_subscription_webhook_activates_subscription(self):
        self.client.force_authenticate(user=self.user)
        payload = {"plan_id": str(self.user_plan.id)}
        checkout_res = self.client.post(self.checkout_url, payload, format='json')
        transaction_id = checkout_res.data["transaction_id"]

        # Call Webhook
        webhook_payload = {
            "transaction_id": transaction_id,
            "status": "SUCCEEDED"
        }
        webhook_res = self.client.post(self.webhook_url, webhook_payload, format='json')
        self.assertEqual(webhook_res.status_code, status.HTTP_200_OK)
        self.assertEqual(webhook_res.data["status"], "ACTIVE")

        sub = Subscription.objects.get(transaction_id=transaction_id)
        self.assertEqual(sub.status, Subscription.SubscriptionStatus.ACTIVE)
        self.assertIsNotNone(sub.starts_at)
        self.assertIsNotNone(sub.ends_at)

    def test_get_current_subscription(self):
        self.client.force_authenticate(user=self.user)

        # Before subscription
        res_empty = self.client.get(self.current_sub_url)
        self.assertEqual(res_empty.status_code, status.HTTP_200_OK)
        self.assertIsNone(res_empty.data["subscription"])

        # After active subscription
        sub = Subscription.objects.create(
            user=self.user,
            plan=self.user_plan,
            status=Subscription.SubscriptionStatus.ACTIVE,
            starts_at=now(),
            ends_at=now() + datetime.timedelta(days=30),
            auto_renew=True
        )

        res_active = self.client.get(self.current_sub_url)
        self.assertEqual(res_active.status_code, status.HTTP_200_OK)
        self.assertEqual(res_active.data["id"], str(sub.id))
        self.assertEqual(res_active.data["plan"]["id"], str(self.user_plan.id))

    def test_cancel_subscription(self):
        self.client.force_authenticate(user=self.user)
        sub = Subscription.objects.create(
            user=self.user,
            plan=self.user_plan,
            status=Subscription.SubscriptionStatus.ACTIVE,
            starts_at=now(),
            ends_at=now() + datetime.timedelta(days=30),
            auto_renew=True
        )

        res = self.client.post(self.cancel_sub_url)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["status"], Subscription.SubscriptionStatus.CANCELLED)

        sub.refresh_from_db()
        self.assertEqual(sub.status, Subscription.SubscriptionStatus.CANCELLED)
        self.assertFalse(sub.auto_renew)


class PlanValidationTests(APITestCase):
    def test_plan_serializer_features_validation_success(self):
        from apps.finance.serializers import PlanSerializer
        payload = {
            "name": "Gold Tier",
            "price": "49.99",
            "currency": "USD",
            "type": "USER",
            "billing_cycle": "MONTHLY",
            "features": [
                {"feature_name": "Journal Entries", "uses_limit": 50, "is_active": True},
                {"name": "Group Joining", "is_active": True},  # Missing uses_limit
                {"feature_name": "Daily Wisdom", "is_active": True}  # Toggle-only
            ]
        }
        serializer = PlanSerializer(data=payload)
        self.assertTrue(serializer.is_valid(), serializer.errors)
        validated = serializer.validated_data
        self.assertEqual(len(validated['features']), 3)
        self.assertEqual(validated['features'][0]['feature_key'], "journal_entries")
        self.assertEqual(validated['features'][0]['feature_name'], "Journal Entries")
        self.assertEqual(validated['features'][0]['uses_limit'], 50)
        self.assertEqual(validated['features'][1]['feature_key'], "group_joining")
        self.assertEqual(validated['features'][1]['feature_name'], "Group Joining")
        self.assertIsNone(validated['features'][1]['uses_limit'])
        self.assertTrue(validated['features'][1]['is_active'])
        self.assertEqual(validated['features'][2]['feature_key'], "daily_wisdom")
        self.assertEqual(validated['features'][2]['feature_name'], "Daily Wisdom")
        self.assertIsNone(validated['features'][2]['uses_limit'])

    def test_plan_serializer_invalid_features_types(self):
        from apps.finance.serializers import PlanSerializer

        # String instead of list
        serializer1 = PlanSerializer(data={"name": "Plan", "price": "10.00", "features": "invalid"})
        self.assertFalse(serializer1.is_valid())
        self.assertIn("features", serializer1.errors)

        # List of strings instead of dicts
        serializer2 = PlanSerializer(data={"name": "Plan", "price": "10.00", "features": ["feature 1"]})
        self.assertFalse(serializer2.is_valid())
        self.assertIn("features", serializer2.errors)

        # Missing feature name in dict
        serializer3 = PlanSerializer(data={"name": "Plan", "price": "10.00", "features": [{"uses_limit": 10}]})
        self.assertFalse(serializer3.is_valid())
        self.assertIn("features", serializer3.errors)

        # Negative uses limit < -1
        serializer4 = PlanSerializer(data={"name": "Plan", "price": "10.00", "features": [{"feature_name": "Journal Entries", "uses_limit": -2}]})
        self.assertFalse(serializer4.is_valid())
        self.assertIn("features", serializer4.errors)

        # Uses limit = -1 is valid (unlimited)
        serializer5 = PlanSerializer(data={"name": "Plan", "price": "10.00", "features": [{"feature_name": "Journal Entries", "uses_limit": -1}]})
        self.assertTrue(serializer5.is_valid(), serializer5.errors)
        self.assertEqual(serializer5.validated_data['features'][0]['uses_limit'], -1)

        # Daily Wisdom is toggle-only and rejects uses_limit
        serializer6 = PlanSerializer(data={"name": "Plan", "price": "10.00", "features": [{"feature_name": "Daily Wisdom", "uses_limit": 5}]})
        self.assertFalse(serializer6.is_valid())
        self.assertIn("features", serializer6.errors)

        # Unknown feature rejected
        serializer7 = PlanSerializer(data={"name": "Plan", "price": "10.00", "features": [{"feature_name": "Unknown Feature"}]})
        self.assertFalse(serializer7.is_valid())
        self.assertIn("features", serializer7.errors)

    def test_plan_management_service_validate_features(self):
        from apps.finance.services.plan_management import validate_plan_features, create_plan, update_plan
        
        # Valid features (including unlimited with uses_limit = -1)
        raw_features = [
            {"feature_name": "Journal Entries", "uses_limit": 20, "is_active": True},
            {"feature_name": "Group Joining", "uses_limit": -1, "is_active": True},
            {"name": "Daily Wisdom"}  # Missing uses_limit & is_active
        ]
        validated = validate_plan_features(raw_features, plan_type='user')
        self.assertEqual(len(validated), 3)
        self.assertEqual(validated[0]['feature_name'], "Journal Entries")
        self.assertEqual(validated[0]['uses_limit'], 20)
        self.assertTrue(validated[0]['is_active'])
        self.assertEqual(validated[1]['feature_name'], "Group Joining")
        self.assertEqual(validated[1]['uses_limit'], -1)
        self.assertEqual(validated[2]['feature_name'], "Daily Wisdom")
        self.assertIsNone(validated[2]['uses_limit'])
        self.assertTrue(validated[2]['is_active'])

        # Service create_plan with features
        plan = create_plan('user', {
            'name': 'Test Plan Feature Svc',
            'price': 15.00,
            'billing_cycle': 'MONTHLY',
            'features': raw_features
        })
        self.assertEqual(len(plan.features), 3)
        self.assertEqual(plan.features[0]['feature_name'], "Journal Entries")
        self.assertEqual(plan.features[0]['uses_limit'], 20)
        self.assertEqual(plan.features[1]['uses_limit'], -1)
        self.assertIsNone(plan.features[2]['uses_limit'])

        # Service update_plan with features
        updated_plan = update_plan('user', str(plan.id), {
            'features': [{"feature_name": "Group Joining", "uses_limit": -1, "is_active": True}]
        })
        self.assertEqual(len(updated_plan.features), 1)
        self.assertEqual(updated_plan.features[0]['feature_name'], "Group Joining")
        self.assertEqual(updated_plan.features[0]['uses_limit'], -1)

    def test_plan_serializer_product_ids_validation(self):
        from apps.finance.serializers import PlanSerializer
        
        # 1. Valid product_ids with multiple platforms
        payload = {
            "name": "Multiplatform Plan",
            "price": "19.99",
            "currency": "USD",
            "type": "USER",
            "billing_cycle": "MONTHLY",
            "features": [{"feature_name": "Journal Entries", "uses_limit": -1, "is_active": True}],
            "product_ids": {
                "ios": "com.coachpearl.monthly.user",
                "android": "com.coachpearl.monthly.user.android",
                "stripe": "prod_stripe_123"
            }
        }
        serializer = PlanSerializer(data=payload)
        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(serializer.validated_data['product_ids']['ios'], "com.coachpearl.monthly.user")
        self.assertEqual(serializer.validated_data['product_ids']['android'], "com.coachpearl.monthly.user.android")
        self.assertEqual(serializer.validated_data['product_ids']['stripe'], "prod_stripe_123")

        # 2. product_ids omitted -> defaults to empty dict {}
        payload_no_products = {
            "name": "Default Plan",
            "price": "9.99",
            "currency": "USD",
            "type": "USER",
            "billing_cycle": "MONTHLY",
            "features": [{"feature_name": "Journal Entries", "is_active": True}]
        }
        serializer2 = PlanSerializer(data=payload_no_products)
        self.assertTrue(serializer2.is_valid(), serializer2.errors)
        self.assertEqual(serializer2.validated_data.get('product_ids', {}), {})

        # 3. product_ids not a dict -> invalid
        payload_invalid = {
            "name": "Invalid Product Plan",
            "price": "9.99",
            "currency": "USD",
            "type": "USER",
            "billing_cycle": "MONTHLY",
            "features": [{"feature_name": "Journal Entries", "is_active": True}],
            "product_ids": "not_a_dict"
        }
        serializer3 = PlanSerializer(data=payload_invalid)
        self.assertFalse(serializer3.is_valid())
        self.assertIn("product_ids", serializer3.errors)


class PayPerCallAndTextAPITests(APITestCase):
    def setUp(self):
        from decimal import Decimal
        from apps.main.models import SiteSetting
        from apps.coaches.models import CoachProfile
        from apps.chat.models import Conversation, ConversationParticipant

        self.site_setting = SiteSetting.get_settings()
        self.site_setting.call_commission_percentage = Decimal('10.00')
        self.site_setting.text_commission_percentage = Decimal('20.00')
        self.site_setting.save()

        self.client_user = User.objects.create_user(
            email="client@example.com",
            password="password123",
            role="user"
        )
        self.coach_user_1 = User.objects.create_user(
            email="coach1@example.com",
            password="password123",
            role="coach"
        )
        self.coach_profile_1 = CoachProfile.objects.create(
            user=self.coach_user_1,
            name="Coach One",
            per_minute_rate=Decimal('10.00'),
            per_text_rate=Decimal('1.50'),
            verified=True,
            status=CoachProfile.CoachStatus.APPROVED
        )

        self.coach_user_2 = User.objects.create_user(
            email="coach2@example.com",
            password="password123",
            role="coach"
        )
        self.coach_profile_2 = CoachProfile.objects.create(
            user=self.coach_user_2,
            name="Coach Two",
            per_minute_rate=Decimal('5.00'),
            per_text_rate=Decimal('2.00'),
            verified=True,
            status=CoachProfile.CoachStatus.APPROVED
        )

        # Authenticate client
        self.client.force_authenticate(user=self.client_user)

    def test_payment_method_setup_and_attach(self):
        # 1. SetupIntent
        setup_res = self.client.post(reverse('payment-method-setup'))
        self.assertEqual(setup_res.status_code, status.HTTP_200_OK)
        self.assertIn("client_secret", setup_res.data)

        # 2. Attach default card
        attach_res = self.client.post(reverse('payment-method-detail'), {
            "payment_method_id": "pm_mock_visa_1234"
        })
        self.assertEqual(attach_res.status_code, status.HTTP_200_OK)
        self.assertTrue(attach_res.data["has_payment_method"])
        self.assertEqual(attach_res.data["payment_method_id"], "pm_mock_visa_1234")

        # 3. Remove default card
        del_res = self.client.delete(reverse('payment-method-detail'))
        self.assertEqual(del_res.status_code, status.HTTP_200_OK)
        self.assertFalse(del_res.data["has_payment_method"])
        self.assertIsNone(del_res.data["payment_method_id"])

    @patch('apps.finance.services.stripe_utils.get_stripe')
    @patch('apps.finance.services.stripe_utils.is_mock_stripe', return_value=False)
    @patch('apps.finance.services.payment_method.is_mock_stripe', return_value=False)
    def test_stale_mock_customer_upgraded_when_live_stripe_configured(
        self,
        _mock_pm_flag,
        _mock_utils_flag,
        mock_get_stripe,
    ):
        from types import SimpleNamespace
        from apps.finance.models import UserPaymentProfile

        profile = UserPaymentProfile.objects.create(
            user=self.client_user,
            stripe_customer_id='cus_mock_old123',
            default_payment_method_id='pm_mock_old123',
            card_brand='visa',
            card_last4='4242',
        )

        mock_stripe = MagicMock()
        mock_stripe.Customer.create.return_value = SimpleNamespace(id='cus_live_real_999')
        mock_stripe.SetupIntent.create.return_value = SimpleNamespace(
            id='seti_live_real_999',
            client_secret='seti_live_real_999_secret_abc',
            status='requires_payment_method',
        )
        mock_get_stripe.return_value = mock_stripe

        setup_res = self.client.post(reverse('payment-method-setup'))
        self.assertEqual(setup_res.status_code, status.HTTP_200_OK)
        self.assertEqual(setup_res.data['customer_id'], 'cus_live_real_999')
        self.assertEqual(setup_res.data['setup_intent_id'], 'seti_live_real_999')

        profile.refresh_from_db()
        self.assertEqual(profile.stripe_customer_id, 'cus_live_real_999')
        self.assertEqual(profile.default_payment_method_id, '')

    def test_pay_per_call_pre_auth_and_second_by_second_settlement(self):
        from decimal import Decimal
        from django.utils import timezone
        from apps.chat.services.call import initiate_call, end_call
        from apps.finance.models import CallAuthorization
        from apps.coaches.models import WalletTransaction

        # Attach payment method
        self.client.post(reverse('payment-method-detail'), {"payment_method_id": "pm_mock_test_call"})

        # Authorize 15-minute call ($10/min * 15 = $150.00)
        auth_res = self.client.post(reverse('pay-per-call-authorize'), {
            "coach_id": str(self.coach_profile_1.id),
            "duration_minutes": 15
        })
        self.assertEqual(auth_res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Decimal(str(auth_res.data["authorized_amount"])), Decimal('150.00'))
        self.assertEqual(auth_res.data["status"], "AUTHORIZED")

        # Initiate call
        call = initiate_call(self.client_user, self.coach_user_1.id)
        call_auth = CallAuthorization.objects.get(id=auth_res.data["id"])
        self.assertEqual(call_auth.call_id, call.id)

        # Simulate call ran for 150 seconds (2.5 minutes)
        call.status = 'ACCEPTED'
        call.started_at = timezone.now() - datetime.timedelta(seconds=150)
        call.duration_seconds = 150
        call.save()

        # End call -> triggers settlement
        end_call(user=self.client_user, call_id=call.id)

        call_auth.refresh_from_db()
        self.assertEqual(call_auth.status, "CAPTURED")
        # 150 sec / 60 sec * $10.00/min = $25.00
        self.assertEqual(call_auth.captured_amount, Decimal('25.00'))
        # 10% platform fee = $2.50, coach earning = $22.50
        self.assertEqual(call_auth.platform_fee, Decimal('2.50'))
        self.assertEqual(call_auth.coach_earning, Decimal('22.50'))

        # Check Coach Wallet
        wallet = self.coach_profile_1.wallet
        self.assertEqual(wallet.withdrawable_balance, Decimal('22.50'))
        tx = wallet.transactions.filter(transaction_type=WalletTransaction.TransactionType.CALL_EARNING).first()
        self.assertIsNotNone(tx)
        self.assertEqual(tx.amount, Decimal('22.50'))

    def test_pay_per_call_14th_minute_reauthorization_extension(self):
        from decimal import Decimal
        from apps.chat.services.call import initiate_call, check_and_reauthorize_active_call
        from apps.finance.models import CallAuthorization

        # Attach payment method
        self.client.post(reverse('payment-method-detail'), {"payment_method_id": "pm_mock_test_ext"})

        auth_res = self.client.post(reverse('pay-per-call-authorize'), {
            "coach_id": str(self.coach_profile_1.id),
            "duration_minutes": 15
        })
        call = initiate_call(self.client_user, self.coach_user_1.id)
        call.status = 'ACCEPTED'
        # Set duration to 850 seconds (14m 10s)
        call.duration_seconds = 850
        call.save()

        result = check_and_reauthorize_active_call(call.id)
        self.assertEqual(result["status"], "extended")
        self.assertEqual(result["new_limit"], 1800)  # Extended to 30 mins

        call_auth = CallAuthorization.objects.get(id=auth_res.data["id"])
        self.assertEqual(call_auth.duration_authorized_seconds, 1800)
        self.assertEqual(call_auth.authorized_amount, Decimal('300.00'))

    def test_pay_per_text_multi_coach_ledger_and_daily_settlement(self):
        from decimal import Decimal
        from apps.chat.services.chat import get_or_create_direct_conversation, create_message
        from apps.finance.models import TextAuthorization
        from apps.coaches.models import WalletTransaction

        # Attach payment method
        self.client.post(reverse('payment-method-detail'), {"payment_method_id": "pm_mock_test_text"})

        # Authorize daily hold of $20.00
        auth_res = self.client.post(reverse('pay-per-text-authorize'), {
            "hold_amount": "20.00"
        })
        self.assertEqual(auth_res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Decimal(str(auth_res.data["authorized_amount"])), Decimal('20.00'))
        self.assertEqual(auth_res.data["status"], "AUTHORIZED")

        # User texts Coach 1 ($1.50 per character) twice with 1-char and 2-char messages -> $4.50?
        # Keep total $3.00 for Coach 1 (two 1-char messages) and $2.00 for Coach 2 (one 1-char message)
        conv1 = get_or_create_direct_conversation(self.client_user, self.coach_user_1)
        create_message(self.client_user, conv1, "A")
        create_message(self.client_user, conv1, "B")

        # Coach 1 replies back to user (Free!)
        create_message(self.coach_user_1, conv1, "Reply from Coach 1 is free!")

        # User texts Coach 2 ($2.00 per character) with 1 char ("C") -> $2.00
        conv2 = get_or_create_direct_conversation(self.client_user, self.coach_user_2)
        create_message(self.client_user, conv2, "C")

        text_auth = TextAuthorization.objects.get(id=auth_res.data["id"])
        # Total used: 2 * 1.50 + 1 * 2.00 = 5.00
        self.assertEqual(text_auth.used_amount, Decimal('5.00'))
        self.assertEqual(text_auth.remaining_amount, Decimal('15.00'))

        # Check status endpoint
        status_res = self.client.get(reverse('pay-per-text-status'))
        self.assertEqual(status_res.status_code, status.HTTP_200_OK)
        self.assertTrue(status_res.data["has_active_authorization"])
        self.assertEqual(len(status_res.data["usages"]), 3)

        # Trigger daily settlement
        settle_res = self.client.post(reverse('pay-per-text-settle'))
        self.assertEqual(settle_res.status_code, status.HTTP_200_OK)
        self.assertEqual(settle_res.data["status"], "SETTLED")
        self.assertEqual(Decimal(str(settle_res.data["captured_amount"])), Decimal('5.00'))

        # Verify Coach 1 Wallet:
        # Gross $3.00, text commission 20% = $0.60 fee, net = $2.40
        w1 = self.coach_profile_1.wallet
        self.assertEqual(w1.withdrawable_balance, Decimal('2.40'))
        tx1 = w1.transactions.filter(transaction_type=WalletTransaction.TransactionType.TEXT_EARNING).first()
        self.assertIsNotNone(tx1)
        self.assertEqual(tx1.amount, Decimal('2.40'))

        # Verify Coach 2 Wallet:
        # Gross $2.00, text commission 20% = $0.40 fee, net = $1.60
        w2 = self.coach_profile_2.wallet
        self.assertEqual(w2.withdrawable_balance, Decimal('1.60'))
        tx2 = w2.transactions.filter(transaction_type=WalletTransaction.TransactionType.TEXT_EARNING).first()
        self.assertIsNotNone(tx2)
        self.assertEqual(tx2.amount, Decimal('1.60'))

    def test_pay_per_text_charges_per_character(self):
        from decimal import Decimal
        from apps.chat.services.chat import get_or_create_direct_conversation, create_message
        from apps.finance.models import TextAuthorization

        self.client.post(reverse('payment-method-detail'), {"payment_method_id": "pm_mock_test_char"})
        auth_res = self.client.post(reverse('pay-per-text-authorize'), {"hold_amount": "30.00"})
        self.assertEqual(auth_res.status_code, status.HTTP_201_CREATED)

        conv1 = get_or_create_direct_conversation(self.client_user, self.coach_user_1)
        # 5 characters * $1.50/char = $7.50
        create_message(self.client_user, conv1, "Hello")

        text_auth = TextAuthorization.objects.get(id=auth_res.data["id"])
        self.assertEqual(text_auth.used_amount, Decimal('7.50'))
        self.assertEqual(text_auth.remaining_amount, Decimal('22.50'))


class DiscountFeatureTests(APITestCase):
    def setUp(self):
        self.admin_user = User.objects.create_user(
            email="admin_discount@example.com",
            password="password123",
            role="admin",
            is_staff=True
        )
        self.client_user = User.objects.create_user(
            email="client_discount@example.com",
            password="password123",
            role="user"
        )
        self.coach_user = User.objects.create_user(
            email="coach_discount@example.com",
            password="password123",
            role="coach"
        )
        CoachProfile.objects.create(
            user=self.coach_user,
            name="Coach Discount Test"
        )

        self.user_plan = Plan.objects.create(
            name="Pro User Plan",
            price=Decimal('100.00'),
            currency='USD',
            type=Plan.PlanType.USER,
            duration_days=30,
            features=[],
            billing_cycle=Plan.BillingCycle.MONTHLY
        )
        self.coach_plan = Plan.objects.create(
            name="Elite Coach Plan",
            price=Decimal('200.00'),
            currency='USD',
            type=Plan.PlanType.COACH,
            duration_days=30,
            features=[],
            billing_cycle=Plan.BillingCycle.MONTHLY
        )

    def test_auto_apply_percentage_discount_for_assigned_user(self):
        # Admin creates 20% discount assigned to client_user for user_plan
        discount = Discount.objects.create(
            name="20% Off for VIP",
            discount_type=Discount.DiscountType.PERCENTAGE,
            discount_value=Decimal('20.00'),
            created_by=self.admin_user,
            is_active=True
        )
        discount.applicable_plans.add(self.user_plan)
        discount.assigned_users.add(self.client_user)

        self.client.force_authenticate(user=self.client_user)

        # 1. Preview discount check endpoint
        check_url = reverse('finance-discounts-check')
        check_res = self.client.post(check_url, {'plan_id': str(self.user_plan.id)})
        self.assertEqual(check_res.status_code, status.HTTP_200_OK)
        self.assertTrue(check_res.data["has_discount"])
        self.assertEqual(check_res.data["original_price"], "100.00")
        self.assertEqual(check_res.data["discount_amount"], "20.00")
        self.assertEqual(check_res.data["final_price"], "80.00")
        self.assertFalse(check_res.data["is_free"])

        # 2. Checkout (auto-apply without passing code)
        checkout_url = reverse('subscription-checkout')
        checkout_res = self.client.post(checkout_url, {'plan_id': str(self.user_plan.id)})
        self.assertEqual(checkout_res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(checkout_res.data["original_amount"], Decimal('100.00'))
        self.assertEqual(checkout_res.data["discount_amount"], Decimal('20.00'))
        self.assertEqual(checkout_res.data["final_amount"], Decimal('80.00'))
        self.assertEqual(checkout_res.data["payment_status"], "PENDING")

        # 3. Simulate Stripe webhook completion
        webhook_url = reverse('mock-payment-webhook')
        sub = Subscription.objects.get(id=checkout_res.data["subscription_id"])
        wb_res = self.client.post(webhook_url, {
            'transaction_id': sub.transaction_id,
            'status': 'SUCCEEDED'
        })
        self.assertEqual(wb_res.status_code, status.HTTP_200_OK)

        sub.refresh_from_db()
        self.assertEqual(sub.status, Subscription.SubscriptionStatus.ACTIVE)
        discount.refresh_from_db()
        self.assertEqual(discount.used_count, 1)

        usage = DiscountUsage.objects.filter(discount=discount, user=self.client_user).first()
        self.assertIsNotNone(usage)
        self.assertEqual(usage.discount_amount, Decimal('20.00'))
        self.assertEqual(usage.final_amount, Decimal('80.00'))

    def test_free_discount_activates_immediately_without_stripe(self):
        # Admin creates FREE discount assigned to coach_user for coach_plan
        discount = Discount.objects.create(
            name="Free Coach Onboarding",
            discount_type=Discount.DiscountType.FREE,
            discount_value=Decimal('0.00'),
            created_by=self.admin_user,
            is_active=True
        )
        discount.applicable_plans.add(self.coach_plan)
        discount.assigned_users.add(self.coach_user)

        self.client.force_authenticate(user=self.coach_user)

        checkout_url = reverse('subscription-checkout')
        checkout_res = self.client.post(checkout_url, {'plan_id': str(self.coach_plan.id)})
        self.assertEqual(checkout_res.status_code, status.HTTP_201_CREATED)
        self.assertTrue(checkout_res.data["is_free"])
        self.assertEqual(checkout_res.data["payment_status"], "ACTIVE")
        self.assertIsNone(checkout_res.data["payment_link"])
        self.assertEqual(checkout_res.data["final_amount"], Decimal('0.00'))

        sub = Subscription.objects.get(id=checkout_res.data["subscription_id"])
        self.assertEqual(sub.status, Subscription.SubscriptionStatus.ACTIVE)
        self.assertIsNotNone(sub.starts_at)
        self.assertIsNotNone(sub.ends_at)

        discount.refresh_from_db()
        self.assertEqual(discount.used_count, 1)

    def test_promo_code_discount(self):
        discount = Discount.objects.create(
            name="Summer Sale $30 Off",
            code="SUMMER30",
            discount_type=Discount.DiscountType.AMOUNT,
            discount_value=Decimal('30.00'),
            created_by=self.admin_user,
            is_active=True
        )
        discount.applicable_plans.add(self.user_plan)

        self.client.force_authenticate(user=self.client_user)

        # Check with valid code
        check_url = reverse('finance-discounts-check')
        check_res = self.client.post(check_url, {
            'plan_id': str(self.user_plan.id),
            'discount_code': 'SUMMER30'
        })
        self.assertEqual(check_res.status_code, status.HTTP_200_OK)
        self.assertTrue(check_res.data["has_discount"])
        self.assertEqual(check_res.data["discount_amount"], "30.00")
        self.assertEqual(check_res.data["final_price"], "70.00")

        # Checkout with invalid code
        checkout_url = reverse('subscription-checkout')
        bad_res = self.client.post(checkout_url, {
            'plan_id': str(self.user_plan.id),
            'discount_code': 'WRONGCODE'
        })
        self.assertEqual(bad_res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("discount_code", bad_res.data)

    def test_plan_list_includes_discounted_price(self):
        # Admin assigns client_user a $15 discount
        discount = Discount.objects.create(
            name="Special $15 Off",
            discount_type=Discount.DiscountType.AMOUNT,
            discount_value=Decimal('15.00'),
            created_by=self.admin_user,
            is_active=True
        )
        discount.applicable_plans.add(self.user_plan)
        discount.assigned_users.add(self.client_user)

        self.client.force_authenticate(user=self.client_user)
        list_url = reverse('finance-plans-list')
        resp = self.client.get(list_url)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

        results = resp.data if isinstance(resp.data, list) else resp.data.get('results', [])
        plan_data = next((p for p in results if p['id'] == str(self.user_plan.id)), None)
        self.assertIsNotNone(plan_data)
        self.assertEqual(plan_data['discount_amount'], "15.00")
        self.assertEqual(plan_data['discounted_price'], "85.00")


class DashboardDiscountAdminAPITests(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            email="admin_dash_discount@example.com",
            password="password123",
            role="admin",
            is_staff=True
        )
        self.user1 = User.objects.create_user(
            email="user1_dash@example.com",
            password="password123",
            role="user"
        )
        self.coach1 = User.objects.create_user(
            email="coach1_dash@example.com",
            password="password123",
            role="coach"
        )
        CoachProfile.objects.create(user=self.coach1, name="Coach One Dash")

        self.plan1 = Plan.objects.create(
            name="Plan 1",
            price=Decimal('50.00'),
            currency='USD',
            type=Plan.PlanType.USER,
            duration_days=30,
            features=[],
            billing_cycle=Plan.BillingCycle.MONTHLY
        )
        self.plan2 = Plan.objects.create(
            name="Plan 2",
            price=Decimal('150.00'),
            currency='USD',
            type=Plan.PlanType.COACH,
            duration_days=30,
            features=[],
            billing_cycle=Plan.BillingCycle.MONTHLY
        )

        self.list_create_url = reverse('dashboard-discounts-list-create')

    def test_admin_create_and_list_discount(self):
        self.client.force_authenticate(user=self.admin)

        payload = {
            "name": "VIP Holiday Special",
            "code": "HOLIDAY50",
            "discount_type": "PERCENTAGE",
            "discount_value": "50.00",
            "applicable_plan_ids": [str(self.plan1.id), str(self.plan2.id)],
            "assigned_user_ids": [str(self.user1.id), str(self.coach1.id)],
            "max_uses": 100,
            "max_uses_per_user": 2,
            "is_active": True
        }
        res = self.client.post(self.list_create_url, payload, format='json')
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res.data["name"], "VIP Holiday Special")
        self.assertEqual(res.data["code"], "HOLIDAY50")
        self.assertEqual(res.data["discount_type"], "PERCENTAGE")
        self.assertEqual(res.data["applicable_plans_count"], 2)
        self.assertEqual(res.data["assigned_users_count"], 2)

        # List discounts
        list_res = self.client.get(self.list_create_url)
        self.assertEqual(list_res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(list_res.data["results"]), 1)

    def test_admin_update_and_delete_discount(self):
        discount = Discount.objects.create(
            name="Old Discount",
            discount_type=Discount.DiscountType.AMOUNT,
            discount_value=Decimal('10.00'),
            created_by=self.admin,
            is_active=True
        )
        detail_url = reverse('dashboard-discounts-detail', kwargs={'pk': discount.id})

        self.client.force_authenticate(user=self.admin)

        # Retrieve
        get_res = self.client.get(detail_url)
        self.assertEqual(get_res.status_code, status.HTTP_200_OK)
        self.assertEqual(get_res.data["name"], "Old Discount")

        # Update (reassign plans and users, change type to FREE)
        patch_payload = {
            "name": "Updated Free Discount",
            "discount_type": "FREE",
            "applicable_plan_ids": [str(self.plan1.id)],
            "assigned_user_ids": [str(self.user1.id)]
        }
        patch_res = self.client.patch(detail_url, patch_payload, format='json')
        self.assertEqual(patch_res.status_code, status.HTTP_200_OK)
        self.assertEqual(patch_res.data["name"], "Updated Free Discount")
        self.assertEqual(patch_res.data["discount_type"], "FREE")
        self.assertEqual(patch_res.data["discount_value"], "0.00")
        self.assertEqual(patch_res.data["applicable_plans_count"], 1)
        self.assertEqual(patch_res.data["assigned_users_count"], 1)

        # Delete
        del_res = self.client.delete(detail_url)
        self.assertEqual(del_res.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Discount.objects.filter(id=discount.id).exists())

    def test_non_admin_cannot_manage_discounts(self):
        self.client.force_authenticate(user=self.user1)
        res = self.client.get(self.list_create_url)
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)


class SubscriptionEntitlementsAndInAppCheckoutAPITest(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            email="ent_admin@example.com",
            password="password123",
            role="admin",
            is_staff=True,
        )
        self.user = User.objects.create_user(
            email="ent_user@example.com",
            password="password123",
            role="user",
        )
        self.coach_user = User.objects.create_user(
            email="ent_coach@example.com",
            password="password123",
            role="coach",
        )
        self.coach_profile = CoachProfile.objects.create(
            user=self.coach_user,
            name="Entitlement Coach",
            verified=True,
            status=CoachProfile.CoachStatus.APPROVED,
        )
        self.user_plan = Plan.objects.create(
            name="Essential",
            price=Decimal('14.99'),
            currency='USD',
            type=Plan.PlanType.USER,
            duration_days=30,
            billing_cycle=Plan.BillingCycle.MONTHLY,
            features=[
                {"feature_key": "daily_wisdom", "feature_name": "Daily Wisdom", "uses_limit": None, "is_active": True},
                {"feature_key": "journal_entries", "feature_name": "Journal Entries", "uses_limit": 1, "is_active": True},
                {"feature_key": "group_joining", "feature_name": "Group Joining", "uses_limit": 1, "is_active": True},
            ],
        )
        self.coach_plan = Plan.objects.create(
            name="Coach Essential",
            price=Decimal('19.99'),
            currency='USD',
            type=Plan.PlanType.COACH,
            duration_days=30,
            billing_cycle=Plan.BillingCycle.MONTHLY,
            features=[
                {"feature_key": "cold_start_messages", "feature_name": "Cold Start Messages", "uses_limit": 8, "is_active": True},
                {"feature_key": "earnings_payouts", "feature_name": "Earning's Payouts", "uses_limit": 1, "is_active": True},
            ],
        )

    @patch('stripe.PaymentIntent.retrieve')
    @patch('stripe.PaymentIntent.create')
    @patch('stripe.Customer.create')
    def test_in_app_payment_sheet_checkout_confirm_and_coach_credit_grant(
        self, mock_cust_create, mock_pi_create, mock_pi_retrieve
    ):
        mock_cust_create.return_value = MagicMock(id='cus_ent_test_1')
        mock_pi_create.return_value = MagicMock(
            id='pi_ent_test_1',
            client_secret='pi_ent_test_1_secret_xyz',
            status='requires_payment_method',
        )
        mock_pi_retrieve.return_value = MagicMock(
            id='pi_ent_test_1',
            status='succeeded',
        )
        from apps.coaches.models import CoachColdMessageCredit, CoachWallet
        from apps.coaches.services.wallet import create_payout_request
        from rest_framework.exceptions import ValidationError as DRFValidationError

        # Coach without active subscription cannot request payout while COACH plans exist
        CoachStripeAccount.objects.create(
            coach=self.coach_profile,
            stripe_account_id='acct_ent_1',
            payouts_enabled=True,
            details_submitted=True,
        )
        CoachWallet.objects.create(coach=self.coach_profile, withdrawable_balance=Decimal('100.00'))
        with self.assertRaises(DRFValidationError):
            create_payout_request(self.coach_profile, Decimal('20.00'))

        # Admin assigns a 50% user-specific discount to this coach
        Discount.objects.create(
            name="Coach Welcome 50%",
            discount_type=Discount.DiscountType.PERCENTAGE,
            discount_value=Decimal('50.00'),
            created_by=self.admin,
            is_active=True,
        ).assigned_users.add(self.coach_user)

        self.client.force_authenticate(user=self.coach_user)
        plans_res = self.client.get(reverse('finance-plans-list'))
        self.assertEqual(plans_res.status_code, status.HTTP_200_OK)
        self.assertEqual(plans_res.data[0]['discounted_price'], '9.99')
        self.assertEqual(plans_res.data[0]['discount_name'], 'Coach Welcome 50%')

        checkout_res = self.client.post(reverse('subscription-checkout'), {
            'plan_id': str(self.coach_plan.id),
            'payment_mode': 'payment_sheet',
        })
        self.assertEqual(checkout_res.status_code, status.HTTP_201_CREATED)
        self.assertIsNotNone(checkout_res.data['client_secret'])
        self.assertIsNone(checkout_res.data['payment_link'])
        self.assertEqual(Decimal(str(checkout_res.data['final_amount'])), Decimal('9.99'))

        # Confirm activates subscription and grants 8 cold start credits idempotently
        confirm_res = self.client.post(reverse('subscription-confirm'), {
            'subscription_id': str(checkout_res.data['subscription_id']),
        })
        self.assertEqual(confirm_res.status_code, status.HTTP_200_OK)
        self.assertEqual(confirm_res.data['status'], Subscription.SubscriptionStatus.ACTIVE)

        wallet_credit = CoachColdMessageCredit.objects.get(coach=self.coach_profile)
        self.assertEqual(wallet_credit.balance, 8)

        # Second confirm is idempotent (still 8 credits)
        self.client.post(reverse('subscription-confirm'), {
            'subscription_id': str(checkout_res.data['subscription_id']),
        })
        wallet_credit.refresh_from_db()
        self.assertEqual(wallet_credit.balance, 8)

        # Payout limit = 1 per cycle -> 1st succeeds, 2nd blocked
        payout1 = create_payout_request(self.coach_profile, Decimal('10.00'))
        self.assertIsNotNone(payout1.id)
        with self.assertRaises(DRFValidationError):
            create_payout_request(self.coach_profile, Decimal('10.00'))

    def test_user_plan_conditions_enforced_for_wisdom_journal_and_groups(self):
        from apps.groups.models import Group, PrivacyLevel
        from apps.main.models import DailyWisdom

        DailyWisdom.objects.create(user=self.admin, content="Stay consistent!", is_active=True)
        owner = self.coach_user
        g1 = Group.objects.create(name="Public Group 1", owner=owner, privacy=PrivacyLevel.PUBLIC)
        g2 = Group.objects.create(name="Public Group 2", owner=owner, privacy=PrivacyLevel.PUBLIC)

        self.client.force_authenticate(user=self.user)

        # Without active subscription, daily_wisdom is locked, journal & group join fail
        home_locked = self.client.get(reverse('home'))
        self.assertEqual(home_locked.status_code, status.HTTP_200_OK)
        self.assertIsNone(home_locked.data['daily_wisdom'])
        self.assertTrue(home_locked.data['daily_wisdom_locked'])

        journal_blocked = self.client.post(reverse('journals'), {
            'content': 'Blocked without plan',
        })
        self.assertEqual(journal_blocked.status_code, status.HTTP_400_BAD_REQUEST)

        join_blocked = self.client.post(reverse('group-join', kwargs={'pk': g1.id}))
        self.assertEqual(join_blocked.status_code, status.HTTP_400_BAD_REQUEST)

        # Assign 100% free discount and activate plan instantly
        Discount.objects.create(
            name="100% Free Gift",
            code="FREEUSER",
            discount_type=Discount.DiscountType.FREE,
            created_by=self.admin,
            is_active=True,
        ).assigned_users.add(self.user)

        free_res = self.client.post(reverse('subscription-checkout'), {
            'plan_id': str(self.user_plan.id),
            'discount_code': 'FREEUSER',
            'payment_mode': 'payment_sheet',
        })
        self.assertEqual(free_res.status_code, status.HTTP_201_CREATED)
        self.assertTrue(free_res.data['is_free'])
        self.assertEqual(free_res.data['payment_status'], 'ACTIVE')

        # Daily wisdom unlocked!
        home_ok = self.client.get(reverse('home'))
        self.assertEqual(home_ok.status_code, status.HTTP_200_OK)
        self.assertEqual(home_ok.data['daily_wisdom'], "Stay consistent!")
        self.assertFalse(home_ok.data['daily_wisdom_locked'])

        # Journal limit = 1 -> 1st succeeds, 2nd blocked
        j1 = self.client.post(reverse('journals'), {
            'content': 'Allowed',
        })
        self.assertEqual(j1.status_code, status.HTTP_201_CREATED)
        j2 = self.client.post(reverse('journals'), {
            'content': 'Over limit',
        })
        self.assertEqual(j2.status_code, status.HTTP_400_BAD_REQUEST)

        # Group join limit = 1 -> g1 succeeds, g2 blocked
        jg1 = self.client.post(reverse('group-join', kwargs={'pk': g1.id}))
        self.assertEqual(jg1.status_code, status.HTTP_201_CREATED)
        jg2 = self.client.post(reverse('group-join', kwargs={'pk': g2.id}))
        self.assertEqual(jg2.status_code, status.HTTP_400_BAD_REQUEST)

    def test_verify_iap_subscription_activates_idempotently_and_validates_product_id(self):
        from apps.coaches.models import CoachColdMessageCredit

        self.coach_plan.product_ids = {
            'ios': 'com.coachpearl.coach.essential',
            'android': 'com.coachpearl.coach.essential',
        }
        self.coach_plan.save(update_fields=['product_ids'])

        self.client.force_authenticate(user=self.coach_user)
        url = reverse('subscription-verify-iap')

        # Mismatched product ID rejected
        bad_res = self.client.post(url, {
            'plan_id': str(self.coach_plan.id),
            'platform': 'android',
            'product_id': 'com.coachpearl.coach.wrong',
            'transaction_id': 'gpa.1234-5678-9012',
            'purchase_token': 'tok_android_abc',
        }, format='json')
        self.assertEqual(bad_res.status_code, status.HTTP_400_BAD_REQUEST)

        # Valid IAP purchase activates plan and grants 8 credits
        ok_res = self.client.post(url, {
            'plan_id': str(self.coach_plan.id),
            'platform': 'android',
            'product_id': 'com.coachpearl.coach.essential',
            'transaction_id': 'gpa.1234-5678-9012',
            'purchase_token': 'tok_android_abc',
        }, format='json')
        self.assertEqual(ok_res.status_code, status.HTTP_200_OK)
        self.assertEqual(ok_res.data['status'], Subscription.SubscriptionStatus.ACTIVE)
        self.assertEqual(ok_res.data['transaction_id'], 'iap_android_gpa.1234-5678-9012')

        credit = CoachColdMessageCredit.objects.get(coach=self.coach_profile)
        self.assertEqual(credit.balance, 8)

        # Repeat verify with same transaction_id is idempotent (no double credit grant)
        repeat_res = self.client.post(url, {
            'plan_id': str(self.coach_plan.id),
            'platform': 'android',
            'product_id': 'com.coachpearl.coach.essential',
            'transaction_id': 'gpa.1234-5678-9012',
            'purchase_token': 'tok_android_abc',
        }, format='json')
        self.assertEqual(repeat_res.status_code, status.HTTP_200_OK)
        self.assertEqual(repeat_res.data['id'], ok_res.data['id'])
        credit.refresh_from_db()
        self.assertEqual(credit.balance, 8)

        # Seeker role cannot verify a COACH IAP plan
        self.client.force_authenticate(user=self.user)
        role_res = self.client.post(url, {
            'plan_id': str(self.coach_plan.id),
            'platform': 'ios',
            'product_id': 'com.coachpearl.coach.essential',
            'transaction_id': '2000000999888',
        }, format='json')
        self.assertEqual(role_res.status_code, status.HTTP_400_BAD_REQUEST)

    @patch('apps.finance.services.subscription_service._verify_google_play_subscription')
    @patch('apps.finance.services.subscription_service._verify_apple_receipt')
    def test_verify_iap_invokes_store_verifiers_when_credentials_configured(
        self, mock_apple_verify, mock_google_verify
    ):
        from django.test import override_settings

        self.coach_plan.product_ids = {
            'ios': 'com.coachpearl.coach.essential',
            'android': 'com.coachpearl.coach.essential',
        }
        self.coach_plan.save(update_fields=['product_ids'])
        self.client.force_authenticate(user=self.coach_user)
        url = reverse('subscription-verify-iap')

        with override_settings(
            APPLE_IAP_SHARED_SECRET='secret_apple_test',
            APPLE_IAP_BUNDLE_ID='com.coachpearl.app',
            GOOGLE_PLAY_PACKAGE_NAME='com.coachpearl.app',
            GOOGLE_PLAY_SERVICE_ACCOUNT_JSON='{"client_email":"sa@test.iam.gserviceaccount.com","private_key":"k"}',
        ):
            ios_res = self.client.post(url, {
                'plan_id': str(self.coach_plan.id),
                'platform': 'ios',
                'product_id': 'com.coachpearl.coach.essential',
                'transaction_id': '2000000111222',
                'receipt_data': 'base64_receipt_sample',
            }, format='json')
            self.assertEqual(ios_res.status_code, status.HTTP_200_OK)
            mock_apple_verify.assert_called_once()

            android_res = self.client.post(url, {
                'plan_id': str(self.coach_plan.id),
                'platform': 'android',
                'product_id': 'com.coachpearl.coach.essential',
                'transaction_id': 'gpa.9999-0000-1111',
                'purchase_token': 'play_token_sample_xyz',
            }, format='json')
            self.assertEqual(android_res.status_code, status.HTTP_200_OK)
            mock_google_verify.assert_called_once()



