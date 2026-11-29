from django.contrib import admin
from unfold.admin import ModelAdmin
from .models import (
    Subscription,
    ServicePayment,
    TalkTime,
    UserPaymentProfile,
    CallAuthorization,
    TextAuthorization,
    TextMessageUsage,
    Discount,
    DiscountUsage
)

@admin.register(Subscription)
class SubscriptionAdmin(ModelAdmin):
    list_display = ('id', 'user', 'plan', 'status', 'starts_at', 'ends_at', 'auto_renew')
    list_filter = ('plan', 'status', 'auto_renew', 'created_at')
    search_fields = ('user__email',)

@admin.register(ServicePayment)
class ServicePaymentAdmin(ModelAdmin):
    list_display = ('id', 'booking', 'user', 'coach', 'amount', 'currency', 'payment_method', 'transaction_id', 'status', 'paid_at')
    list_filter = ('status', 'currency', 'payment_method', 'paid_at')
    search_fields = ('user__email', 'coach__user__email', 'transaction_id')

@admin.register(TalkTime)
class TalkTimeAdmin(ModelAdmin):
    list_display = ('id', 'user', 'total_minutes', 'started_at', 'ended_at')
    list_filter = ('started_at',)
    search_fields = ('user__email',)


@admin.register(UserPaymentProfile)
class UserPaymentProfileAdmin(ModelAdmin):
    list_display = ('id', 'user', 'stripe_customer_id', 'default_payment_method_id', 'card_brand', 'card_last4', 'created_at')
    search_fields = ('user__email', 'stripe_customer_id', 'card_last4')


@admin.register(CallAuthorization)
class CallAuthorizationAdmin(ModelAdmin):
    list_display = ('id', 'user', 'coach', 'call', 'status', 'rate_per_minute', 'authorized_amount', 'captured_amount', 'created_at')
    list_filter = ('status', 'created_at')
    search_fields = ('user__email', 'coach__name', 'stripe_payment_intent_id')


@admin.register(TextAuthorization)
class TextAuthorizationAdmin(ModelAdmin):
    list_display = ('id', 'user', 'status', 'authorized_amount', 'used_amount', 'captured_amount', 'valid_until', 'created_at')
    list_filter = ('status', 'created_at')
    search_fields = ('user__email', 'stripe_payment_intent_id')


@admin.register(TextMessageUsage)
class TextMessageUsageAdmin(ModelAdmin):
    list_display = ('id', 'text_authorization', 'sender', 'coach', 'amount', 'coach_earning', 'is_settled', 'created_at')
    list_filter = ('is_settled', 'created_at')
    search_fields = ('sender__email', 'coach__name')


@admin.register(Discount)
class DiscountAdmin(ModelAdmin):
    list_display = ('id', 'name', 'code', 'discount_type', 'discount_value', 'is_active', 'used_count', 'max_uses', 'created_at')
    list_filter = ('discount_type', 'is_active', 'created_at')
    search_fields = ('name', 'code')


@admin.register(DiscountUsage)
class DiscountUsageAdmin(ModelAdmin):
    list_display = ('id', 'discount', 'user', 'original_amount', 'discount_amount', 'final_amount', 'created_at')
    list_filter = ('created_at',)
    search_fields = ('discount__name', 'user__email')


