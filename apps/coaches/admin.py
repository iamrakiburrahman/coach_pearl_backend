from django.contrib import admin
from unfold.admin import ModelAdmin
from .models import (
    CoachProfile, CoachCertification, CoachReview, Schedule, Service,
    BookingSession, BookingRescheduleRequest, Availability, Unavailability,
    BiddingAutomationConfig, BiddingSession, BiddingSlot,
    CoachBid, BiddingLotteryTicket, BiddingTicketPurchase, CoachStripeAccount,
    CoachWallet, PayoutRequest, WalletTransaction
)

@admin.register(CoachProfile)
class CoachProfileAdmin(ModelAdmin):
    list_display = ('id', 'user', 'location', 'rating', 'total_reviews', 'verified', 'created_at')
    list_filter = ('verified', 'location', 'created_at')
    search_fields = ('user__email', 'location')

@admin.register(CoachCertification)
class CoachCertificationAdmin(ModelAdmin):
    list_display = ('id', 'coach_profile', 'file', 'created_at')
    search_fields = ('coach_profile__user__email',)

@admin.register(CoachReview)
class CoachReviewAdmin(ModelAdmin):
    list_display = ('id', 'coach', 'user', 'rating', 'created_at')
    list_filter = ('rating', 'created_at')
    search_fields = ('coach__user__email', 'user__email')

@admin.register(Schedule)
class ScheduleAdmin(ModelAdmin):
    list_display = ('id', 'coach', 'title', 'start_time', 'end_time', 'recurring')
    list_filter = ('recurring', 'start_time')
    search_fields = ('coach__user__email', 'title')

@admin.register(Service)
class ServiceAdmin(ModelAdmin):
    list_display = ('id', 'coach', 'title', 'duration', 'price', 'is_active')
    list_filter = ('is_active', 'duration')
    search_fields = ('coach__user__email', 'title')

@admin.register(BookingSession)
class BookingSessionAdmin(ModelAdmin):
    list_display = ('id', 'coach', 'user', 'service', 'status', 'booked_at')
    list_filter = ('status', 'booked_at')
    search_fields = ('coach__user__email', 'user__email', 'notes')

@admin.register(BookingRescheduleRequest)
class BookingRescheduleRequestAdmin(ModelAdmin):
    list_display = ('id', 'booking', 'requested_by', 'status', 'desired_start_time', 'desired_end_time', 'created_at')
    list_filter = ('status', 'created_at')
    search_fields = ('booking__id', 'requested_by__email', 'reason', 'reject_reason')

@admin.register(Availability)
class AvailabilityAdmin(ModelAdmin):
    list_display = ('id', 'coach', 'day_of_week', 'start_time', 'end_time')
    list_filter = ('day_of_week',)
    search_fields = ('coach__user__email',)

@admin.register(Unavailability)
class UnavailabilityAdmin(ModelAdmin):
    list_display = ('id', 'coach', 'start_date', 'end_date', 'start_time', 'end_time')
    list_filter = ('start_date',)
    search_fields = ('coach__user__email',)

@admin.register(BiddingAutomationConfig)
class BiddingAutomationConfigAdmin(ModelAdmin):
    list_display = ('id', 'title', 'is_enabled', 'auto_renew', 'cycle_duration_minutes', 'featured_duration_minutes', 'updated_at')
    list_filter = ('is_enabled', 'auto_renew', 'updated_at')
    search_fields = ('title',)

@admin.register(BiddingSession)
class BiddingSessionAdmin(ModelAdmin):
    list_display = ('id', 'title', 'status', 'auto_generated', 'bidding_start_date', 'bidding_end_date', 'featured_start_date', 'featured_end_date', 'is_finalized')
    list_filter = ('status', 'is_finalized', 'auto_generated', 'bidding_start_date', 'featured_start_date')
    search_fields = ('id', 'title')

@admin.register(BiddingSlot)
class BiddingSlotAdmin(ModelAdmin):
    list_display = ('id', 'bidding_session', 'slot_number', 'slot_type', 'minimum_price', 'winning_coach', 'winning_bid_amount')
    list_filter = ('slot_type', 'slot_number', 'created_at')
    search_fields = ('id', 'bidding_session__title', 'winning_coach__name')

@admin.register(CoachBid)
class CoachBidAdmin(ModelAdmin):
    list_display = ('id', 'bidding_session', 'slot', 'coach', 'amount', 'status', 'updated_at')
    list_filter = ('status', 'created_at', 'updated_at')
    search_fields = ('coach__name', 'coach__user__email')

@admin.register(BiddingLotteryTicket)
class BiddingLotteryTicketAdmin(ModelAdmin):
    list_display = ('id', 'bidding_session', 'coach', 'ticket_number', 'purchase_price', 'is_winner', 'created_at')
    list_filter = ('is_winner', 'created_at')
    search_fields = ('ticket_number', 'coach__name', 'coach__user__email')

@admin.register(BiddingTicketPurchase)
class BiddingTicketPurchaseAdmin(ModelAdmin):
    list_display = ('id', 'bidding_session', 'coach', 'quantity', 'total_amount', 'status', 'transaction_id', 'created_at')
    list_filter = ('status', 'created_at')
    search_fields = ('transaction_id', 'coach__name', 'coach__user__email')

@admin.register(CoachStripeAccount)
class CoachStripeAccountAdmin(ModelAdmin):
    list_display = ('id', 'coach', 'stripe_account_id', 'status', 'details_submitted', 'charges_enabled', 'payouts_enabled', 'created_at')
    list_filter = ('status', 'details_submitted', 'charges_enabled', 'payouts_enabled', 'created_at')
    search_fields = ('stripe_account_id', 'coach__user__email')


@admin.register(CoachWallet)
class CoachWalletAdmin(ModelAdmin):
    list_display = ('id', 'coach', 'pending_balance', 'withdrawable_balance', 'currency', 'updated_at')
    list_filter = ('currency', 'created_at', 'updated_at')
    search_fields = ('coach__user__email', 'coach__name')


@admin.register(PayoutRequest)
class PayoutRequestAdmin(ModelAdmin):
    list_display = ('id', 'coach', 'amount', 'currency', 'status', 'stripe_transfer_id', 'requested_at', 'processed_at')
    list_filter = ('status', 'currency', 'requested_at', 'processed_at')
    search_fields = ('coach__user__email', 'coach__name', 'stripe_transfer_id')


@admin.register(WalletTransaction)
class WalletTransactionAdmin(ModelAdmin):
    list_display = ('id', 'wallet', 'transaction_type', 'gross_amount', 'commission_amount', 'amount', 'created_at')
    list_filter = ('transaction_type', 'created_at')
    search_fields = ('wallet__coach__user__email', 'description')


from .models import CoachColdMessageCredit, ColdMessageCreditTransaction, CoachFollowUp

@admin.register(CoachColdMessageCredit)
class CoachColdMessageCreditAdmin(ModelAdmin):
    list_display = ('id', 'coach', 'balance', 'updated_at', 'created_at')
    search_fields = ('coach__user__email', 'coach__name')


@admin.register(ColdMessageCreditTransaction)
class ColdMessageCreditTransactionAdmin(ModelAdmin):
    list_display = ('id', 'credit_wallet', 'transaction_type', 'amount', 'balance_after', 'created_at')
    list_filter = ('transaction_type', 'created_at')
    search_fields = ('credit_wallet__coach__user__email', 'description')


@admin.register(CoachFollowUp)
class CoachFollowUpAdmin(ModelAdmin):
    list_display = ('id', 'coach', 'frequency', 'is_active', 'updated_at', 'created_at')
    list_filter = ('frequency', 'is_active', 'created_at')
    search_fields = ('coach__user__email', 'coach__name', 'message')



