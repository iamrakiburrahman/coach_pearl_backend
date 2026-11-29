from decimal import Decimal
import uuid
from django.db import models
from django.conf import settings
from django.utils import timezone
from .enums import UserPlanFeature, CoachPlanFeature, PlanFeature


class Plan(models.Model):
    class PlanType(models.TextChoices):
        USER = 'USER', 'User'
        COACH = 'COACH', 'Coach'
    class BillingCycle(models.TextChoices):
        WEEKLY = 'WEEKLY', 'Weekly'
        BI_WEEKLY = 'BI_WEEKLY', 'Bi-Weekly'
        MONTHLY = 'MONTHLY', 'Monthly'
        THREE_MONTHS = 'THREE_MONTHS', '3 Months'
        SIX_MONTHS = 'SIX_MONTHS', '6 Months'
        YEARLY = 'YEARLY', 'Yearly'
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=50)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    currency = models.CharField(max_length=10, default='USD')
    type = models.CharField(max_length=10, choices=PlanType.choices)
    duration_days = models.IntegerField()  # Duration of the plan in days
    features = models.JSONField()  # List of features included in the plan
    product_ids = models.JSONField(default=dict, blank=True)  # RevenueCat product IDs per platform
    is_active = models.BooleanField(default=True)
    billing_cycle = models.CharField(max_length=20, choices=BillingCycle.choices, default=BillingCycle.MONTHLY)

    class Meta:
        db_table = 'plans'
        indexes = [
            models.Index(fields=['name']),
        ]

    def __str__(self):
        return f"Plan {self.name} (${self.price})"

class Subscription(models.Model):
    class SubscriptionStatus(models.TextChoices):
        ACTIVE = 'ACTIVE', 'Active'
        PENDING = 'PENDING', 'Pending'
        CANCELLED = 'CANCELLED', 'Cancelled'
        EXPIRED = 'EXPIRED', 'Expired'
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='subscriptions')
    plan = models.ForeignKey(Plan, on_delete=models.CASCADE, related_name='subscriptions')
    status = models.CharField(max_length=20, choices=SubscriptionStatus.choices, default=SubscriptionStatus.PENDING)
    transaction_id = models.CharField(max_length=255, unique=True, null=True, blank=True)
    discount = models.ForeignKey('finance.Discount', on_delete=models.SET_NULL, null=True, blank=True, related_name='subscriptions')
    discount_amount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    final_amount = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    starts_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateTimeField(null=True, blank=True)
    auto_renew = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'subscriptions'
        indexes = [
            models.Index(fields=['user', 'status']),
            models.Index(fields=['ends_at']),
            models.Index(fields=['transaction_id']),
        ]

    def __str__(self):
        return f"Subscription {self.plan} ({self.status}) for {self.user.email}"


class Discount(models.Model):
    class DiscountType(models.TextChoices):
        AMOUNT = 'AMOUNT', 'Fixed Amount'
        PERCENTAGE = 'PERCENTAGE', 'Percentage'
        FREE = 'FREE', 'Free'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    code = models.CharField(max_length=50, blank=True, null=True, unique=True, db_index=True)
    discount_type = models.CharField(max_length=20, choices=DiscountType.choices)
    discount_value = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))

    applicable_plans = models.ManyToManyField(Plan, related_name='discounts', blank=True)
    assigned_users = models.ManyToManyField(settings.AUTH_USER_MODEL, related_name='assigned_discounts', blank=True)

    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='created_discounts')

    start_date = models.DateTimeField(blank=True, null=True)
    end_date = models.DateTimeField(blank=True, null=True)
    max_uses = models.PositiveIntegerField(blank=True, null=True)
    max_uses_per_user = models.PositiveIntegerField(default=1)
    used_count = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'discounts'
        indexes = [
            models.Index(fields=['code']),
            models.Index(fields=['is_active']),
            models.Index(fields=['start_date', 'end_date']),
        ]

    def __str__(self):
        return f"Discount {self.name} ({self.discount_type}: {self.discount_value})"


class DiscountUsage(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    discount = models.ForeignKey(Discount, on_delete=models.CASCADE, related_name='usages')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='discount_usages')
    subscription = models.ForeignKey(Subscription, on_delete=models.SET_NULL, null=True, blank=True, related_name='discount_usages')
    original_amount = models.DecimalField(max_digits=10, decimal_places=2)
    discount_amount = models.DecimalField(max_digits=10, decimal_places=2)
    final_amount = models.DecimalField(max_digits=10, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'discount_usages'
        indexes = [
            models.Index(fields=['discount', 'user']),
            models.Index(fields=['user', 'created_at']),
        ]

    def __str__(self):
        return f"Usage of {self.discount.name} by {self.user.email} (-${self.discount_amount})"



class ServicePayment(models.Model):
    class ServicePaymentChoice(models.TextChoices):
        SUCCEEDED = 'SUCCEEDED', 'Succeeded'
        FAILED = 'FAILED', 'Failed'
        PENDING = 'PENDING', 'Pending'
        REFUNDED = 'REFUNDED', 'Refunded'
        CANCELED = 'CANCELED', 'Canceled'
        CANCELED_BY_STRIPE = 'CANCELED_BY_STRIPE', 'Canceled by Stripe'
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    booking = models.ForeignKey('coaches.BookingSession', on_delete=models.CASCADE, related_name='payments')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='service_payments')
    coach = models.ForeignKey('coaches.CoachProfile', on_delete=models.CASCADE, related_name='payments')
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    commission_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))
    platform_fee = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    net_amount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    currency = models.CharField(max_length=10, default='USD')
    payment_method = models.CharField(max_length=50)
    transaction_id = models.CharField(max_length=255, unique=True)
    status = models.CharField(max_length=20, choices=ServicePaymentChoice.choices, default=ServicePaymentChoice.PENDING)
    paid_at = models.DateTimeField(blank=True, null=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'service_payments'
        indexes = [
            models.Index(fields=['booking']),
            models.Index(fields=['user']),
            models.Index(fields=['coach']),
            models.Index(fields=['transaction_id']),
        ]

    def __str__(self):
        return f"Payment {self.id} for Booking {self.booking.id} (${self.amount})"


class TalkTime(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='talk_times')
    total_minutes = models.IntegerField()
    started_at = models.DateTimeField()
    ended_at = models.DateTimeField()

    class Meta:
        db_table = 'talk_times'
        indexes = [
            models.Index(fields=['user', 'started_at']),
        ]

    def __str__(self):
        return f"TalkTime {self.id} (User: {self.user.email}, Minutes: {self.total_minutes})"


class UserPaymentProfile(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='payment_profile')
    stripe_customer_id = models.CharField(max_length=255, unique=True, blank=True, null=True)
    default_payment_method_id = models.CharField(max_length=255, blank=True, null=True)
    card_brand = models.CharField(max_length=50, blank=True, null=True)
    card_last4 = models.CharField(max_length=10, blank=True, null=True)
    card_exp_month = models.IntegerField(blank=True, null=True)
    card_exp_year = models.IntegerField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'user_payment_profiles'
        indexes = [
            models.Index(fields=['stripe_customer_id']),
        ]

    def __str__(self):
        return f"Payment Profile for {self.user.email} ({self.card_brand} ****{self.card_last4})"


class CallAuthorization(models.Model):
    class AuthStatus(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        AUTHORIZED = 'AUTHORIZED', 'Authorized'
        REAUTHORIZED = 'REAUTHORIZED', 'Reauthorized'
        CAPTURED = 'CAPTURED', 'Captured'
        RELEASED = 'RELEASED', 'Released'
        EXPIRED = 'EXPIRED', 'Expired'
        FAILED = 'FAILED', 'Failed'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='call_authorizations')
    coach = models.ForeignKey('coaches.CoachProfile', on_delete=models.CASCADE, related_name='call_authorizations')
    call = models.OneToOneField('chat.Call', on_delete=models.SET_NULL, null=True, blank=True, related_name='authorization')
    stripe_payment_intent_id = models.CharField(max_length=255, unique=True)
    reauth_payment_intent_id = models.CharField(max_length=255, blank=True, null=True)
    client_secret = models.CharField(max_length=255, blank=True, null=True)
    status = models.CharField(max_length=20, choices=AuthStatus.choices, default=AuthStatus.PENDING)
    rate_per_minute = models.DecimalField(max_digits=10, decimal_places=2)
    authorized_amount = models.DecimalField(max_digits=10, decimal_places=2)
    duration_authorized_seconds = models.PositiveIntegerField(default=900)  # 15 minutes initial
    captured_amount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    commission_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))
    platform_fee = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    coach_earning = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    reauth_attempts = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    captured_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        db_table = 'call_authorizations'
        indexes = [
            models.Index(fields=['user', 'status']),
            models.Index(fields=['coach', 'status']),
            models.Index(fields=['stripe_payment_intent_id']),
        ]

    def __str__(self):
        return f"Call Auth {self.id} for {self.user.email} -> Coach {self.coach.id} (${self.authorized_amount} - {self.status})"


class TextAuthorization(models.Model):
    class AuthStatus(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        AUTHORIZED = 'AUTHORIZED', 'Authorized'
        SETTLED = 'SETTLED', 'Settled'
        RELEASED = 'RELEASED', 'Released'
        EXPIRED = 'EXPIRED', 'Expired'
        FAILED = 'FAILED', 'Failed'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='text_authorizations')
    stripe_payment_intent_id = models.CharField(max_length=255, unique=True)
    client_secret = models.CharField(max_length=255, blank=True, null=True)
    status = models.CharField(max_length=20, choices=AuthStatus.choices, default=AuthStatus.PENDING)
    authorized_amount = models.DecimalField(max_digits=10, decimal_places=2)
    used_amount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    captured_amount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    valid_until = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)
    settled_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        db_table = 'text_authorizations'
        indexes = [
            models.Index(fields=['user', 'status']),
            models.Index(fields=['stripe_payment_intent_id']),
            models.Index(fields=['valid_until']),
        ]

    def __str__(self):
        return f"Text Auth {self.id} for {self.user.email} (${self.used_amount}/${self.authorized_amount} - {self.status})"

    @property
    def remaining_amount(self) -> Decimal:
        return max(Decimal('0.00'), self.authorized_amount - self.used_amount)


class TextMessageUsage(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    text_authorization = models.ForeignKey(TextAuthorization, on_delete=models.CASCADE, related_name='usages')
    message = models.OneToOneField('chat.ConversationMessage', on_delete=models.CASCADE, related_name='text_usage')
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='sent_text_usages')
    coach = models.ForeignKey('coaches.CoachProfile', on_delete=models.CASCADE, related_name='text_usages')
    rate = models.DecimalField(max_digits=10, decimal_places=2)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    commission_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))
    platform_fee = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    coach_earning = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    is_settled = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'text_message_usages'
        indexes = [
            models.Index(fields=['text_authorization', 'is_settled']),
            models.Index(fields=['sender', 'created_at']),
            models.Index(fields=['coach', 'created_at']),
        ]

    def __str__(self):
        return f"TextUsage {self.id} on Auth {self.text_authorization.id} (${self.amount}) to Coach {self.coach.id}"
