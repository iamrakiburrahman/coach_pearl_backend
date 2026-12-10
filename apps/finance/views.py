from decimal import Decimal
from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions, status
from rest_framework.response import Response

from .models import Plan
from .serializers import (
    MockPaymentWebhookSerializer, 
    PlanSerializer, 
    SubscriptionSerializer, 
    SubscribeCheckoutSerializer,
    SubscriptionConfirmSerializer,
    VerifyIAPSubscriptionSerializer,
    DiscountCheckSerializer
)
from .services.plan_management import list_plans_by_type
from .services.discount_service import find_eligible_discount
from .services.subscription_service import (
    list_active_plans_for_user,
    get_current_active_subscription,
    initiate_subscription_checkout,
    confirm_subscription_payment,
    verify_iap_subscription_purchase,
    cancel_active_subscription
)
from .services.webhooks import process_mock_payment_webhook, process_stripe_webhook


class PlanListView(generics.ListAPIView):
    """
    GET /api/v1/finance/plans/
    List active subscription plans matching the user's role (User or Coach).
    Query params:
    - type: (optional) 'USER' or 'COACH'
    """
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = PlanSerializer

    def get_queryset(self):
        plan_type = self.request.query_params.get('type')
        return list_active_plans_for_user(self.request.user, plan_type=plan_type)


class CurrentSubscriptionView(generics.GenericAPIView):
    """
    GET /api/v1/finance/subscriptions/current/
    Retrieve the authenticated user's current active subscription.
    """
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = SubscriptionSerializer

    def get(self, request, *args, **kwargs):
        subscription = get_current_active_subscription(request.user)
        if not subscription:
            return Response({"subscription": None, "detail": "No active subscription found."}, status=status.HTTP_200_OK)
        
        serializer = self.get_serializer(subscription)
        return Response(serializer.data, status=status.HTTP_200_OK)


class SubscribeCheckoutView(generics.GenericAPIView):
    """
    POST /api/v1/finance/subscriptions/checkout/
    Initiate subscription purchase for a user or coach.
    Payload:
    - plan_id: UUID of active plan
    """
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = SubscribeCheckoutSerializer

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        plan_id = serializer.validated_data['plan_id']
        discount_code = serializer.validated_data.get('discount_code')
        payment_mode = serializer.validated_data.get('payment_mode', 'checkout_session')
        checkout_data = initiate_subscription_checkout(
            user=request.user,
            plan_id=plan_id,
            discount_code=discount_code,
            payment_mode=payment_mode,
        )
        return Response(checkout_data, status=status.HTTP_201_CREATED)


class ConfirmSubscriptionPaymentView(generics.GenericAPIView):
    """
    POST /api/v1/finance/subscriptions/confirm/
    Verify and activate a PENDING subscription after Stripe PaymentSheet or Checkout completion.
    Payload:
    - subscription_id: (optional) UUID of subscription
    """
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = SubscriptionConfirmSerializer

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        subscription_id = serializer.validated_data.get('subscription_id')
        subscription = confirm_subscription_payment(
            user=request.user,
            subscription_id=str(subscription_id) if subscription_id else None,
        )
        return Response(SubscriptionSerializer(subscription, context={'request': request}).data, status=status.HTTP_200_OK)


class VerifyIAPSubscriptionView(generics.GenericAPIView):
    """
    POST /api/v1/finance/subscriptions/verify-iap/
    Verify an Apple App Store or Google Play Store in-app subscription purchase
    and activate the matching subscription plan for the authenticated user or coach.
    """
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = VerifyIAPSubscriptionSerializer

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        subscription = verify_iap_subscription_purchase(
            user=request.user,
            platform=serializer.validated_data['platform'],
            product_id=serializer.validated_data['product_id'],
            plan_id=str(serializer.validated_data['plan_id']) if serializer.validated_data.get('plan_id') else None,
            transaction_id=serializer.validated_data.get('transaction_id', ''),
            purchase_token=serializer.validated_data.get('purchase_token', ''),
            receipt_data=serializer.validated_data.get('receipt_data', ''),
            discount_code=serializer.validated_data.get('discount_code'),
        )
        return Response(SubscriptionSerializer(subscription, context={'request': request}).data, status=status.HTTP_200_OK)


class DiscountCheckView(generics.GenericAPIView):
    """
    POST /api/v1/finance/discounts/check/
    Checks and previews applicable discount for a subscription plan.
    Payload:
    - plan_id: UUID of plan
    - discount_code: (optional) coupon code
    """
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = DiscountCheckSerializer

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        plan = get_object_or_404(Plan, id=serializer.validated_data['plan_id'], is_active=True)
        code = serializer.validated_data.get('discount_code')

        eligible = find_eligible_discount(user=request.user, plan=plan, code=code)
        if not eligible:
            return Response({
                "has_discount": False,
                "plan_id": str(plan.id),
                "plan_name": plan.name,
                "original_price": str(plan.price),
                "discount_amount": "0.00",
                "final_price": str(plan.price),
                "is_free": False,
                "discount": None
            }, status=status.HTTP_200_OK)

        discount_obj, discount_amount, final_amount = eligible
        return Response({
            "has_discount": True,
            "plan_id": str(plan.id),
            "plan_name": plan.name,
            "original_price": str(plan.price),
            "discount_amount": str(discount_amount),
            "final_price": str(final_amount),
            "is_free": (final_amount == Decimal('0.00')),
            "discount": {
                "id": str(discount_obj.id),
                "name": discount_obj.name,
                "code": discount_obj.code,
                "discount_type": discount_obj.discount_type,
                "discount_value": str(discount_obj.discount_value)
            }
        }, status=status.HTTP_200_OK)


class CancelSubscriptionView(generics.GenericAPIView):
    """
    POST /api/v1/finance/subscriptions/cancel/
    Cancel current active subscription for user or coach.
    """
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = SubscriptionSerializer

    def post(self, request, *args, **kwargs):
        subscription = cancel_active_subscription(user=request.user)
        serializer = self.get_serializer(subscription)
        return Response(serializer.data, status=status.HTTP_200_OK)


class MockPaymentWebhookView(generics.GenericAPIView):
    """
    POST /api/v1/finance/webhook/
    Unified Stripe Webhook.
    Handles:
    - Stripe Connect account updates ('account.updated', 'account.application.deauthorized')
    - Stripe Checkout / Payment Intent webhooks
    - Mock / legacy payment webhooks ({ "transaction_id": "...", "status": "..." })
    """
    permission_classes = [permissions.AllowAny]
    serializer_class = MockPaymentWebhookSerializer

    def post(self, request, *args, **kwargs):
        sig_header = request.headers.get('Stripe-Signature') or request.META.get('HTTP_STRIPE_SIGNATURE')
        payload_bytes = request.body

        result = process_stripe_webhook(
            payload_bytes=payload_bytes,
            sig_header=sig_header,
            data=request.data if isinstance(request.data, dict) else {}
        )
        return Response(result, status=status.HTTP_200_OK)


class PaymentMethodSetupView(generics.GenericAPIView):
    """
    POST /api/finance/payment-method/setup/
    Initiate card setup by creating a Stripe SetupIntent.
    """
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, *args, **kwargs):
        from .services.payment_method import initiate_card_setup
        setup_data = initiate_card_setup(request.user)
        return Response(setup_data, status=status.HTTP_200_OK)


class PaymentMethodDetailView(generics.GenericAPIView):
    """
    GET /api/finance/payment-method/
    Get current saved card details.

    POST /api/finance/payment-method/
    Attach and set default payment method.
    """
    permission_classes = [permissions.IsAuthenticated]

    def get_serializer_class(self):
        from .serializers import AttachPaymentMethodSerializer
        return AttachPaymentMethodSerializer

    def get(self, request, *args, **kwargs):
        from .services.payment_method import get_user_payment_details
        data = get_user_payment_details(request.user)
        return Response(data, status=status.HTTP_200_OK)

    def post(self, request, *args, **kwargs):
        from .serializers import AttachPaymentMethodSerializer
        from .services.payment_method import attach_and_set_default_card, get_user_payment_details
        serializer = AttachPaymentMethodSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        pm_id = serializer.validated_data['payment_method_id']
        attach_and_set_default_card(request.user, pm_id)
        details = get_user_payment_details(request.user)
        return Response(details, status=status.HTTP_200_OK)

    def delete(self, request, *args, **kwargs):
        from .services.payment_method import detach_default_card, get_user_payment_details
        detach_default_card(request.user)
        details = get_user_payment_details(request.user)
        return Response(details, status=status.HTTP_200_OK)


class CallPreAuthorizationView(generics.GenericAPIView):
    """
    POST /api/finance/pay-per-call/authorize/
    Place a pre-authorization hold (e.g. 15 minutes) before calling a coach without a booking.
    """
    permission_classes = [permissions.IsAuthenticated]

    def get_serializer_class(self):
        from .serializers import CallPreAuthorizationRequestSerializer
        return CallPreAuthorizationRequestSerializer

    def post(self, request, *args, **kwargs):
        from .serializers import CallPreAuthorizationRequestSerializer, CallAuthorizationSerializer
        from .services.pay_per_call import create_call_pre_authorization

        serializer = CallPreAuthorizationRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        coach_id = serializer.validated_data['coach_id']
        duration_minutes = serializer.validated_data.get('duration_minutes', 15)

        call_auth = create_call_pre_authorization(
            user=request.user,
            coach_id=coach_id,
            duration_minutes=duration_minutes
        )
        resp_serializer = CallAuthorizationSerializer(call_auth)
        return Response(resp_serializer.data, status=status.HTTP_201_CREATED)


class CallAuthorizationDetailView(generics.GenericAPIView):
    """
    GET /api/finance/pay-per-call/status/
    Query active or specific call authorization.
    Query params: call_id, auth_id, or coach_id
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, *args, **kwargs):
        from .models import CallAuthorization
        from .serializers import CallAuthorizationSerializer

        auth_id = request.query_params.get('auth_id')
        call_id = request.query_params.get('call_id')
        coach_id = request.query_params.get('coach_id')

        qs = CallAuthorization.objects.filter(user=request.user)
        if auth_id:
            auth = qs.filter(id=auth_id).first()
        elif call_id:
            auth = qs.filter(call_id=call_id).first()
        elif coach_id:
            auth = qs.filter(coach_id=coach_id).order_by('-created_at').first()
        else:
            auth = qs.order_by('-created_at').first()

        if not auth:
            return Response({"detail": "No call authorization found."}, status=status.HTTP_404_NOT_FOUND)

        if auth.status == CallAuthorization.AuthStatus.PENDING:
            from .services.stripe_utils import sync_pending_payment_intent_authorization
            sync_pending_payment_intent_authorization(auth, CallAuthorization.AuthStatus.AUTHORIZED)

        return Response(CallAuthorizationSerializer(auth).data, status=status.HTTP_200_OK)


class CallDurationCheckView(generics.GenericAPIView):
    """
    POST /api/finance/pay-per-call/check-duration/
    Checks in-progress call duration against authorized limits and handles 14-minute background re-auth.
    Payload: {"call_id": "<uuid>"}
    """
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, *args, **kwargs):
        from apps.chat.services.call import check_and_reauthorize_active_call
        call_id = request.data.get('call_id')
        if not call_id:
            return Response({"call_id": "This field is required."}, status=status.HTTP_400_BAD_REQUEST)

        result = check_and_reauthorize_active_call(call_id)
        return Response(result, status=status.HTTP_200_OK)


class TextPreAuthorizationView(generics.GenericAPIView):
    """
    GET /api/finance/pay-per-text/status/
    Get current user's active daily text authorization and usages.

    POST /api/finance/pay-per-text/authorize/
    Place a daily text pre-authorization hold ($10 or $20).
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, *args, **kwargs):
        from .services.pay_per_text import get_active_text_authorization
        from .serializers import TextAuthorizationSerializer, TextMessageUsageSerializer

        active_auth = get_active_text_authorization(request.user)
        if not active_auth:
            return Response({
                "has_active_authorization": False,
                "authorization": None,
                "usages": []
            }, status=status.HTTP_200_OK)

        auth_data = TextAuthorizationSerializer(active_auth).data
        usages = active_auth.usages.all().order_by('-created_at')[:20]
        usage_data = TextMessageUsageSerializer(usages, many=True).data

        return Response({
            "has_active_authorization": True,
            "authorization": auth_data,
            "usages": usage_data
        }, status=status.HTTP_200_OK)

    def post(self, request, *args, **kwargs):
        from .serializers import TextPreAuthorizationRequestSerializer, TextAuthorizationSerializer
        from .services.pay_per_text import get_or_create_daily_text_authorization

        serializer = TextPreAuthorizationRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        hold_amount = serializer.validated_data.get('hold_amount', 10.00)
        text_auth = get_or_create_daily_text_authorization(request.user, hold_amount=hold_amount)
        return Response(TextAuthorizationSerializer(text_auth).data, status=status.HTTP_201_CREATED)


class SettleDailyTextView(generics.GenericAPIView):
    """
    POST /api/finance/pay-per-text/settle/
    Settles the user's active daily text pre-authorization (or all expired daily texts if admin/cron).
    """
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, *args, **kwargs):
        from .services.pay_per_text import (
            get_active_text_authorization,
            settle_text_authorization,
            settle_all_expired_text_authorizations
        )
        from .serializers import TextAuthorizationSerializer

        is_batch = request.data.get('batch', False)
        if is_batch and (request.user.is_staff or getattr(request.user, 'role', '') == 'admin'):
            count = settle_all_expired_text_authorizations()
            return Response({"settled_count": count}, status=status.HTTP_200_OK)

        active_auth = get_active_text_authorization(request.user)
        if not active_auth:
            return Response({"detail": "No active text authorization to settle."}, status=status.HTTP_400_BAD_REQUEST)

        settled = settle_text_authorization(active_auth)
        return Response(TextAuthorizationSerializer(settled).data, status=status.HTTP_200_OK)

