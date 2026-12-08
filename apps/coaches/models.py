import re
import uuid
from decimal import Decimal
from typing import Optional

from django.db import models
from django.conf import settings

class CoachProfile(models.Model):
    class CoachStatus(models.TextChoices):
        APPROVED = 'approved', 'Approved'
        PENDING = 'pending', 'Pending'
        REJECTED = 'rejected', 'Rejected'
        BLOCKED = 'blocked', 'Blocked'
        INACTIVE = 'inactive', 'Inactive'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='coach_profile')
    name = models.CharField(max_length=255, blank=True, null=True)
    location = models.CharField(max_length=255, blank=True, null=True)
    description = models.TextField(blank=True, null=True)
    rating = models.DecimalField(max_digits=3, decimal_places=2, default=0.00)
    total_reviews = models.IntegerField(default=0)
    verified = models.BooleanField(default=False)
    status = models.CharField(max_length=20, choices=CoachStatus.choices, default=CoachStatus.PENDING)
    
    # Onboarding fields
    specialties = models.JSONField(default=list, blank=True)
    coaching_styles = models.JSONField(default=list, blank=True)
    years_of_experience = models.IntegerField(blank=True, null=True)
    expertise_level = models.CharField(max_length=255, blank=True, null=True)
    elevator_pitch = models.CharField(max_length=250, blank=True, null=True)
    bio = models.TextField(blank=True, null=True)
    avatar = models.FileField(upload_to='coach_avatars/', blank=True, null=True)
    
    per_minute_rate = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    is_per_minute_active = models.BooleanField(default=True)
    per_text_rate = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    is_per_text_active = models.BooleanField(default=True)
    cancellation_policy = models.TextField(blank=True, null=True)
    cancellation_prior = models.CharField(max_length=50, blank=True, null=True)
    
    profile_completed = models.BooleanField(default=False)
    
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'coach_profiles'
        indexes = [
            models.Index(fields=['rating']),
            models.Index(fields=['verified']),
        ]

    def __str__(self):
        return f"Coach Profile of {self.user.email}"


class CoachCertification(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    coach_profile = models.ForeignKey(CoachProfile, on_delete=models.CASCADE, related_name='certifications')
    file = models.FileField(upload_to='certifications/')
    name = models.CharField(max_length=255, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'coach_certifications'

    def __str__(self):
        return f"Certification {self.id} for Coach {self.coach_profile.id}"


class CoachReview(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    coach = models.ForeignKey(CoachProfile, on_delete=models.CASCADE, related_name='reviews')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='coach_reviews')
    rating = models.IntegerField()
    review = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'coach_reviews'
        indexes = [
            models.Index(fields=['coach', 'rating']),
        ]

    def __str__(self):
        return f"Review {self.id} for Coach {self.coach.id} by {self.user.email}"

class FeaturedCoach(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    coach = models.ForeignKey(CoachProfile, on_delete=models.CASCADE, related_name='featured_entries')
    featured_at = models.DateTimeField(auto_now_add=True)
    slot_number = models.IntegerField()

    class Meta:
        db_table = 'featured_coaches'
        indexes = [
            models.Index(fields=['coach']),
        ]
        unique_together = ('coach', 'slot_number', 'id')

    def __str__(self):
        return f"Featured Coach {self.coach.id}"

class Schedule(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    coach = models.ForeignKey(CoachProfile, on_delete=models.CASCADE, related_name='schedules')
    title = models.CharField(max_length=255)
    start_time = models.DateTimeField()
    end_time = models.DateTimeField()
    recurring = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'schedules'
        indexes = [
            models.Index(fields=['coach', 'start_time', 'end_time']),
        ]

    def __str__(self):
        return f"Schedule {self.title} for Coach {self.coach.id}"


class Service(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    coach = models.ForeignKey(CoachProfile, on_delete=models.CASCADE, related_name='services')
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True, null=True)
    duration = models.IntegerField()  # in minutes
    price = models.DecimalField(max_digits=10, decimal_places=2)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'services'
        indexes = [
            models.Index(fields=['coach', 'is_active']),
        ]

    def __str__(self):
        return f"{self.title} (${self.price})"


class BookingSession(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    coach = models.ForeignKey(CoachProfile, on_delete=models.CASCADE, related_name='bookings')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='bookings')
    service = models.ForeignKey(Service, on_delete=models.CASCADE, related_name='bookings')
    schedule = models.ForeignKey(Schedule, on_delete=models.CASCADE, related_name='bookings')
    status = models.CharField(max_length=50, default='PENDING')  # PENDING, CONFIRMED, COMPLETED, CANCELLED
    meeting_link = models.CharField(max_length=255, blank=True, null=True)
    notes = models.TextField(blank=True, null=True)
    cancellation_reason = models.TextField(blank=True, null=True)
    cancelled_at = models.DateTimeField(blank=True, null=True)
    reminder_sent = models.BooleanField(default=False, db_index=True)
    booked_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'booking_sessions'
        indexes = [
            models.Index(fields=['coach', 'status']),
            models.Index(fields=['user', 'status']),
        ]

    def __str__(self):
        return f"Booking {self.id} (User: {self.user.email}, Coach: {self.coach.id})"


class BookingRescheduleRequest(models.Model):
    class RescheduleStatus(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        ACCEPTED = 'ACCEPTED', 'Accepted'
        REJECTED = 'REJECTED', 'Rejected'
        CANCELLED = 'CANCELLED', 'Cancelled'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    booking = models.ForeignKey(BookingSession, on_delete=models.CASCADE, related_name='reschedule_requests')
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='reschedule_requests')
    original_start_time = models.DateTimeField()
    original_end_time = models.DateTimeField()
    desired_start_time = models.DateTimeField()
    desired_end_time = models.DateTimeField()
    reason = models.TextField(blank=True, null=True)
    reject_reason = models.TextField(blank=True, null=True)
    status = models.CharField(
        max_length=20,
        choices=RescheduleStatus.choices,
        default=RescheduleStatus.PENDING
    )
    responded_at = models.DateTimeField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'booking_reschedule_requests'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['booking', 'status']),
            models.Index(fields=['status', 'created_at']),
            models.Index(fields=['requested_by', 'status']),
        ]

    def __str__(self):
        return f"RescheduleRequest {self.id} for Booking {self.booking_id} ({self.status})"


class Availability(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    coach = models.ForeignKey(CoachProfile, on_delete=models.CASCADE, related_name='availabilities')
    day_of_week = models.CharField(max_length=20)  # e.g., MONDAY, TUESDAY
    start_time = models.TimeField()
    end_time = models.TimeField()

    class Meta:
        db_table = 'availabilities'
        indexes = [
            models.Index(fields=['coach', 'day_of_week']),
        ]

    def __str__(self):
        return f"Availability {self.day_of_week} ({self.start_time} - {self.end_time})"


class Unavailability(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    coach = models.ForeignKey(CoachProfile, on_delete=models.CASCADE, related_name='unavailabilities')
    start_date = models.DateField()
    end_date = models.DateField()
    start_time = models.TimeField()
    end_time = models.TimeField()

    class Meta:
        db_table = 'unavailabilities'
        indexes = [
            models.Index(fields=['coach', 'start_date', 'end_date']),
        ]

    def __str__(self):
        return f"Unavailability {self.start_date} to {self.end_date}"


class BiddingAutomationConfig(models.Model):
    """
    Singleton-style configuration controlling automated recurring bidding cycles.
    When is_enabled and auto_renew are True, expired active sessions are
    automatically finalized and immediately followed by a new active session.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    is_enabled = models.BooleanField(default=True)
    auto_renew = models.BooleanField(default=True)
    title = models.CharField(max_length=255, default="Featured Slots Bidding")

    # Recurring cycle durations in minutes (e.g., 1440 = 24h, 10080 = 7 days)
    cycle_duration_minutes = models.PositiveIntegerField(default=1440)
    featured_duration_minutes = models.PositiveIntegerField(default=1440)

    # Default slot minimum prices & lottery ticket price for auto-generated cycles
    slot_1_min_price = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    slot_2_min_price = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    slot_3_min_price = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    slot_4_min_price = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    ticket_price = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))

    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='updated_bidding_configs'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'bidding_automation_configs'
        ordering = ['-updated_at']

    def __str__(self):
        state = "Enabled" if self.is_enabled else "Offline"
        renew = "Auto-Renew" if self.auto_renew else "Manual"
        return f"{self.title} ({state}, {renew}, {self.cycle_duration_minutes}m)"


class BiddingSession(models.Model):
    class SessionStatus(models.TextChoices):
        DRAFT = 'DRAFT', 'Draft'
        ACTIVE = 'ACTIVE', 'Active'
        CLOSED = 'CLOSED', 'Closed'
        CANCELLED = 'CANCELLED', 'Cancelled'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=255, default="Featured Slots Bidding")
    status = models.CharField(max_length=20, choices=SessionStatus.choices, default=SessionStatus.ACTIVE)
    
    # 4 Bidding Slot Minimum Prices
    slot_1_min_price = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    slot_2_min_price = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    slot_3_min_price = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    slot_4_min_price = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    
    # 5th Slot Ticket Price
    ticket_price = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    
    # Bidding Active Duration
    bidding_start_date = models.DateTimeField()
    bidding_end_date = models.DateTimeField()
    
    # Featured Position Duration
    featured_start_date = models.DateTimeField()
    featured_end_date = models.DateTimeField()
    
    # Finalization & Automation metadata
    is_finalized = models.BooleanField(default=False)
    finalized_at = models.DateTimeField(null=True, blank=True)
    auto_generated = models.BooleanField(default=False)
    cycle_duration_minutes = models.PositiveIntegerField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='created_bidding_sessions'
    )
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'bidding_sessions'
        indexes = [
            models.Index(fields=['status', 'bidding_start_date', 'bidding_end_date']),
            models.Index(fields=['featured_start_date', 'featured_end_date']),
        ]
        ordering = ['-bidding_start_date']

    def __str__(self):
        return f"{self.title} ({self.status}) [{self.bidding_start_date.strftime('%Y-%m-%d')} - {self.bidding_end_date.strftime('%Y-%m-%d')}]"


class BiddingSlot(models.Model):
    class SlotType(models.TextChoices):
        BIDDING = 'BIDDING', 'Competitive Bidding'
        LOTTERY = 'LOTTERY', 'Lottery'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    bidding_session = models.ForeignKey(BiddingSession, on_delete=models.CASCADE, related_name='slots')
    slot_number = models.PositiveSmallIntegerField()  # 1 to 5
    slot_type = models.CharField(max_length=20, choices=SlotType.choices, default=SlotType.BIDDING)
    minimum_price = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    
    winning_coach = models.ForeignKey(CoachProfile, null=True, blank=True, on_delete=models.SET_NULL, related_name='won_slots')
    winning_bid_amount = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    winning_ticket = models.ForeignKey('BiddingLotteryTicket', null=True, blank=True, on_delete=models.SET_NULL, related_name='winning_for_slot')
    
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'bidding_slots'
        unique_together = ('bidding_session', 'slot_number')
        ordering = ['slot_number']

    def __str__(self):
        return f"Slot {self.slot_number} ({self.slot_type}) - Session {self.bidding_session.id}"


class CoachBid(models.Model):
    class BidStatus(models.TextChoices):
        ACTIVE = 'ACTIVE', 'Active'
        OUTBID = 'OUTBID', 'Outbid'
        WON = 'WON', 'Won'
        LOST = 'LOST', 'Lost'
        CANCELLED = 'CANCELLED', 'Cancelled'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    bidding_session = models.ForeignKey(BiddingSession, on_delete=models.CASCADE, related_name='bids')
    slot = models.ForeignKey(BiddingSlot, on_delete=models.CASCADE, related_name='bids')
    coach = models.ForeignKey(CoachProfile, on_delete=models.CASCADE, related_name='bids')
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=20, choices=BidStatus.choices, default=BidStatus.ACTIVE)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'coach_bids'
        unique_together = ('bidding_session', 'slot', 'coach')
        indexes = [
            models.Index(fields=['bidding_session', 'slot', 'amount']),
            models.Index(fields=['coach', 'status']),
        ]
        ordering = ['-amount', 'updated_at']

    def __str__(self):
        return f"Bid ${self.amount} on Slot {self.slot.slot_number} by Coach {self.coach.id}"


class BiddingTicketPurchase(models.Model):
    class PurchaseStatus(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        SUCCEEDED = 'SUCCEEDED', 'Succeeded'
        FAILED = 'FAILED', 'Failed'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    bidding_session = models.ForeignKey(BiddingSession, on_delete=models.CASCADE, related_name='ticket_purchases')
    coach = models.ForeignKey(CoachProfile, on_delete=models.CASCADE, related_name='ticket_purchases')
    quantity = models.PositiveIntegerField()
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    total_amount = models.DecimalField(max_digits=10, decimal_places=2)
    currency = models.CharField(max_length=10, default='USD')
    payment_method = models.CharField(max_length=50, default='stripe')
    transaction_id = models.CharField(max_length=255, unique=True)
    status = models.CharField(max_length=20, choices=PurchaseStatus.choices, default=PurchaseStatus.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'bidding_ticket_purchases'
        indexes = [
            models.Index(fields=['bidding_session', 'coach']),
            models.Index(fields=['transaction_id']),
            models.Index(fields=['status']),
        ]

    def __str__(self):
        return f"Purchase {self.id}: {self.quantity} tickets for ${self.total_amount} ({self.status})"


class BiddingLotteryTicket(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    bidding_session = models.ForeignKey(BiddingSession, on_delete=models.CASCADE, related_name='lottery_tickets')
    coach = models.ForeignKey(CoachProfile, on_delete=models.CASCADE, related_name='lottery_tickets')
    ticket_number = models.CharField(max_length=64, unique=True)
    purchase_price = models.DecimalField(max_digits=10, decimal_places=2)
    is_winner = models.BooleanField(default=False)
    purchase = models.ForeignKey(BiddingTicketPurchase, null=True, blank=True, on_delete=models.SET_NULL, related_name='tickets')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'bidding_lottery_tickets'
        indexes = [
            models.Index(fields=['bidding_session', 'coach']),
            models.Index(fields=['ticket_number']),
        ]

    def __str__(self):
        return f"Ticket {self.ticket_number} for Coach {self.coach.id}"


class CoachingStyleOption(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'coaching_style_options'
        verbose_name = 'Coaching Style Option'
        verbose_name_plural = 'Coaching Style Options'

    def __str__(self):
        return self.name


class ExpertiseArea(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'expertise_areas'
        verbose_name = 'Expertise Area'
        verbose_name_plural = 'Expertise Areas'

    def __str__(self):
        return self.name


class ExpertiseLevel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'expertise_levels'
        verbose_name = 'Expertise Level'
        verbose_name_plural = 'Expertise Levels'

    def __str__(self):
        return self.name


class CoachStripeAccount(models.Model):
    class AccountStatus(models.TextChoices):
        PENDING = 'pending', 'Pending'
        ACTIVE = 'active', 'Active'
        RESTRICTED = 'restricted', 'Restricted'
        DISABLED = 'disabled', 'Disabled'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    coach = models.OneToOneField(CoachProfile, on_delete=models.CASCADE, related_name='stripe_account')
    stripe_account_id = models.CharField(max_length=255, unique=True)
    account_type = models.CharField(max_length=50, default='express')
    country = models.CharField(max_length=10, default='US', blank=True, null=True)
    currency = models.CharField(max_length=10, default='usd', blank=True, null=True)
    details_submitted = models.BooleanField(default=False)
    charges_enabled = models.BooleanField(default=False)
    payouts_enabled = models.BooleanField(default=False)
    status = models.CharField(max_length=20, choices=AccountStatus.choices, default=AccountStatus.PENDING)
    requirements = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'coach_stripe_accounts'
        indexes = [
            models.Index(fields=['stripe_account_id']),
            models.Index(fields=['status']),
        ]

    def __str__(self):
        return f"Stripe Account {self.stripe_account_id} for Coach {self.coach.id}"


class CoachWallet(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    coach = models.OneToOneField(CoachProfile, on_delete=models.CASCADE, related_name='wallet')
    pending_balance = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    withdrawable_balance = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    currency = models.CharField(max_length=10, default='USD')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'coach_wallets'
        indexes = [
            models.Index(fields=['coach']),
        ]

    def __str__(self):
        return f"Wallet for Coach {self.coach.id} (Withdrawable: ${self.withdrawable_balance}, Pending: ${self.pending_balance})"

    @property
    def total_balance(self) -> Decimal:
        return self.pending_balance + self.withdrawable_balance


class PayoutRequest(models.Model):
    class PayoutStatus(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        APPROVED = 'APPROVED', 'Approved'
        REJECTED = 'REJECTED', 'Rejected'
        FAILED = 'FAILED', 'Failed'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    coach = models.ForeignKey(CoachProfile, on_delete=models.CASCADE, related_name='payout_requests')
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=10, default='USD')
    status = models.CharField(max_length=20, choices=PayoutStatus.choices, default=PayoutStatus.PENDING)
    stripe_transfer_id = models.CharField(max_length=255, blank=True, null=True)
    rejection_reason = models.TextField(blank=True, null=True)
    requested_at = models.DateTimeField(auto_now_add=True)
    processed_at = models.DateTimeField(blank=True, null=True)
    processed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name='processed_payouts'
    )

    class Meta:
        db_table = 'payout_requests'
        indexes = [
            models.Index(fields=['coach', 'status']),
            models.Index(fields=['status', 'requested_at']),
        ]
        ordering = ['-requested_at']

    def __str__(self):
        return f"Payout {self.id} for Coach {self.coach.id} (${self.amount} - {self.status})"


class WalletTransaction(models.Model):
    class TransactionType(models.TextChoices):
        SESSION_PENDING_CREDIT = 'SESSION_PENDING_CREDIT', 'Session Pending Credit'
        SESSION_AVAILABLE_RELEASE = 'SESSION_AVAILABLE_RELEASE', 'Session Available Release'
        CALL_EARNING = 'CALL_EARNING', 'Call Earning'
        TEXT_EARNING = 'TEXT_EARNING', 'Text Earning'
        PAYOUT_HOLD = 'PAYOUT_HOLD', 'Payout Hold'
        PAYOUT_DEDUCTION = 'PAYOUT_DEDUCTION', 'Payout Deduction'
        PAYOUT_REVERSAL = 'PAYOUT_REVERSAL', 'Payout Reversal'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    wallet = models.ForeignKey(CoachWallet, on_delete=models.CASCADE, related_name='transactions')
    booking = models.ForeignKey(
        BookingSession,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name='wallet_transactions'
    )
    payout_request = models.ForeignKey(
        PayoutRequest,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name='wallet_transactions'
    )
    call = models.ForeignKey(
        'chat.Call',
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name='wallet_transactions'
    )
    text_usage = models.ForeignKey(
        'finance.TextMessageUsage',
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name='wallet_transactions'
    )
    transaction_type = models.CharField(max_length=50, choices=TransactionType.choices)
    gross_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    commission_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))
    commission_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    amount = models.DecimalField(max_digits=12, decimal_places=2)  # Net amount changed
    description = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'wallet_transactions'
        indexes = [
            models.Index(fields=['wallet', 'transaction_type']),
            models.Index(fields=['booking']),
            models.Index(fields=['payout_request']),
            models.Index(fields=['created_at']),
        ]
        ordering = ['-created_at']

    def __str__(self):
        return f"Transaction {self.id} on Wallet {self.wallet.id} ({self.transaction_type}: ${self.amount})"


class CoachColdMessageCredit(models.Model):
    """
    Tracks the cold message credit balance for a coach.
    Credits can be granted from subscriptions or purchased manually.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    coach = models.OneToOneField(CoachProfile, on_delete=models.CASCADE, related_name='cold_message_credit')
    balance = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'coach_cold_message_credits'

    def __str__(self):
        return f"Cold Message Credits for Coach {self.coach.id}: {self.balance}"


class ColdMessageCreditTransaction(models.Model):
    """
    Ledger of credit transactions for a coach's cold message credit wallet.
    """
    class TransactionType(models.TextChoices):
        SUBSCRIPTION_GRANT = 'SUBSCRIPTION_GRANT', 'Subscription Grant'
        MANUAL_PURCHASE = 'MANUAL_PURCHASE', 'Manual Purchase'
        MESSAGE_SENT = 'MESSAGE_SENT', 'Message Sent'
        ADMIN_ADJUSTMENT = 'ADMIN_ADJUSTMENT', 'Admin Adjustment'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    credit_wallet = models.ForeignKey(CoachColdMessageCredit, on_delete=models.CASCADE, related_name='transactions')
    amount = models.IntegerField()  # Positive for additions, negative for deductions
    balance_after = models.PositiveIntegerField()
    transaction_type = models.CharField(max_length=50, choices=TransactionType.choices)
    description = models.CharField(max_length=255, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'cold_message_credit_transactions'
        indexes = [
            models.Index(fields=['credit_wallet', 'created_at']),
            models.Index(fields=['transaction_type']),
        ]
        ordering = ['-created_at']

    def __str__(self):
        return f"Credit Tx {self.id}: {self.transaction_type} ({self.amount}) - Balance: {self.balance_after}"


class CreditPack(models.Model):
    """Configurable cold-message credit packs managed from the admin dashboard."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    slug = models.SlugField(max_length=50, unique=True, null=True, blank=True)
    name = models.CharField(max_length=120)
    credits = models.PositiveIntegerField()
    price = models.DecimalField(max_digits=10, decimal_places=2)
    currency = models.CharField(max_length=10, default='USD')
    is_active = models.BooleanField(default=True)
    sort_order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'credit_packs'
        ordering = ['sort_order', 'credits', 'price', 'created_at']

    def __str__(self):
        return f"{self.name} ({self.credits} credits - {self.price} {self.currency})"


class CoachCreditPurchase(models.Model):
    """Tracks Stripe credit-pack purchases made by coaches for cold outreach."""

    class PurchaseStatus(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        SUCCEEDED = 'SUCCEEDED', 'Succeeded'
        FAILED = 'FAILED', 'Failed'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    coach = models.ForeignKey(
        CoachProfile,
        on_delete=models.CASCADE,
        related_name='credit_purchases',
    )
    pack_id = models.CharField(max_length=50)
    credits = models.PositiveIntegerField()
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    currency = models.CharField(max_length=10, default='USD')
    stripe_payment_intent_id = models.CharField(
        max_length=255,
        unique=True,
        null=True,
        blank=True,
    )
    status = models.CharField(
        max_length=20,
        choices=PurchaseStatus.choices,
        default=PurchaseStatus.PENDING,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'coach_credit_purchases'
        indexes = [
            models.Index(fields=['coach', 'status']),
            models.Index(fields=['stripe_payment_intent_id']),
        ]
        ordering = ['-created_at']

    def __str__(self):
        return f"CreditPurchase {self.id}: {self.credits} credits (${self.amount} - {self.status})"


class FollowUpFrequency(models.TextChoices):
    """Preset labels kept for options UI / backward compatibility."""
    SEVEN_DAYS = '7_days', '7 Days'
    THIRTY_DAYS = '30_days', '30 Days'
    SIXTY_DAYS = '60_days', '60 Days'
    NINETY_DAYS = '90_days', '90 Days'
    SIX_MONTHS = '6_months', '6 Months'
    TWELVE_MONTHS = '12_months', '12 Months'
    FOURTEEN_MONTHS = '14_months', '14 Months'


FREQUENCY_DAYS_MAP = {
    FollowUpFrequency.SEVEN_DAYS: 7,
    FollowUpFrequency.THIRTY_DAYS: 30,
    FollowUpFrequency.SIXTY_DAYS: 60,
    FollowUpFrequency.NINETY_DAYS: 90,
    FollowUpFrequency.SIX_MONTHS: 180,
    FollowUpFrequency.TWELVE_MONTHS: 365,
    FollowUpFrequency.FOURTEEN_MONTHS: 420,
}

# Coaches may configure any positive day count (1, 2, 3, …), not only presets.
MIN_FOLLOW_UP_DAYS = 1
MAX_FOLLOW_UP_DAYS = 3650


def frequency_from_days(days: int) -> str:
    return f'{int(days)}_days'


def parse_days_from_frequency(frequency: str) -> Optional[int]:
    """Resolve a stored frequency value to an integer day count."""
    if not frequency:
        return None
    if frequency in FREQUENCY_DAYS_MAP:
        return FREQUENCY_DAYS_MAP[frequency]
    match = re.fullmatch(r'(\d+)_days?', str(frequency).strip().lower())
    if not match:
        return None
    return int(match.group(1))


def normalize_frequency(val: str) -> str:
    """
    Normalize free-form frequency input into `{n}_days` (or a legacy preset key).

    Accepts presets (`7_days`, `6_months`, …) and arbitrary day counts
    (`1`, `2 days`, `15_days`, …).
    """
    cleaned = str(val).strip().lower().replace(' ', '_').replace('-', '_')
    mapping = {
        '7_days': FollowUpFrequency.SEVEN_DAYS,
        '7days': FollowUpFrequency.SEVEN_DAYS,
        '7_day': FollowUpFrequency.SEVEN_DAYS,
        '7': FollowUpFrequency.SEVEN_DAYS,

        '30_days': FollowUpFrequency.THIRTY_DAYS,
        '30days': FollowUpFrequency.THIRTY_DAYS,
        '30_day': FollowUpFrequency.THIRTY_DAYS,
        '30': FollowUpFrequency.THIRTY_DAYS,

        '60_days': FollowUpFrequency.SIXTY_DAYS,
        '60days': FollowUpFrequency.SIXTY_DAYS,
        '60_day': FollowUpFrequency.SIXTY_DAYS,
        '60': FollowUpFrequency.SIXTY_DAYS,

        '90_days': FollowUpFrequency.NINETY_DAYS,
        '90days': FollowUpFrequency.NINETY_DAYS,
        '90_day': FollowUpFrequency.NINETY_DAYS,
        '90': FollowUpFrequency.NINETY_DAYS,

        '6_months': FollowUpFrequency.SIX_MONTHS,
        '6months': FollowUpFrequency.SIX_MONTHS,
        '6_month': FollowUpFrequency.SIX_MONTHS,
        '6m': FollowUpFrequency.SIX_MONTHS,

        '12_months': FollowUpFrequency.TWELVE_MONTHS,
        '12months': FollowUpFrequency.TWELVE_MONTHS,
        '12_month': FollowUpFrequency.TWELVE_MONTHS,
        '12m': FollowUpFrequency.TWELVE_MONTHS,

        '14_months': FollowUpFrequency.FOURTEEN_MONTHS,
        '14months': FollowUpFrequency.FOURTEEN_MONTHS,
        '14_month': FollowUpFrequency.FOURTEEN_MONTHS,
        '14m': FollowUpFrequency.FOURTEEN_MONTHS,
    }
    if cleaned in mapping:
        return mapping[cleaned]

    # Any positive integer day count: "1", "2_days", "15days", "3_day"
    match = re.fullmatch(r'(\d+)(?:_?days?)?', cleaned)
    if match:
        return frequency_from_days(int(match.group(1)))
    return cleaned


def frequency_display_label(frequency: str) -> str:
    days = parse_days_from_frequency(frequency)
    if days == 1:
        return '1 Day'
    if days and days > 0:
        # Prefer preset labels when they match (e.g. 6_months -> "6 Months")
        for value, label in FollowUpFrequency.choices:
            if value == frequency:
                return label
        return f'{days} Days'
    return frequency or ''


class CoachFollowUp(models.Model):
    """
    Automated follow-up message configuration set by a coach for a day interval.
    Frequency is stored as `{n}_days` (legacy presets like `6_months` still work).
    One follow-up message per coach + frequency.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    coach = models.ForeignKey(CoachProfile, on_delete=models.CASCADE, related_name='follow_ups')
    # Free-form `{n}_days` (or legacy preset). Choices removed so any day count is allowed.
    frequency = models.CharField(max_length=50)
    message = models.TextField(help_text="Automated follow-up text to send clients")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'coach_follow_ups'
        constraints = [
            models.UniqueConstraint(fields=['coach', 'frequency'], name='unique_coach_follow_up_frequency')
        ]
        indexes = [
            models.Index(fields=['coach', 'frequency']),
            models.Index(fields=['coach', 'is_active']),
        ]
        ordering = ['created_at']

    @property
    def days_interval(self) -> int:
        return parse_days_from_frequency(self.frequency) or 0

    def get_frequency_display(self) -> str:
        return frequency_display_label(self.frequency)

    def __str__(self):
        return f"Follow-up for Coach {self.coach.id} ({self.get_frequency_display()})"
