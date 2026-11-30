from django.urls import path
from . import views
from apps.dashboard.views import DashboardFinancialStatsView

urlpatterns = [
    path('plans/', views.PlanListView.as_view(), name='finance-plans-list'),
    path('discounts/check/', views.DiscountCheckView.as_view(), name='finance-discounts-check'),
    path('subscriptions/current/', views.CurrentSubscriptionView.as_view(), name='current-subscription'),
    path('subscriptions/checkout/', views.SubscribeCheckoutView.as_view(), name='subscription-checkout'),
    path('subscriptions/confirm/', views.ConfirmSubscriptionPaymentView.as_view(), name='subscription-confirm'),
    path('subscriptions/verify-iap/', views.VerifyIAPSubscriptionView.as_view(), name='subscription-verify-iap'),
    path('subscriptions/cancel/', views.CancelSubscriptionView.as_view(), name='subscription-cancel'),
    path('webhook/', views.MockPaymentWebhookView.as_view(), name='mock-payment-webhook'),
    path('financial-stats/', DashboardFinancialStatsView.as_view(), name='finance-financial-stats'),
    path('stats/', DashboardFinancialStatsView.as_view(), name='finance-stats'),

    # Payment Methods
    path('payment-method/setup/', views.PaymentMethodSetupView.as_view(), name='payment-method-setup'),
    path('payment-method/', views.PaymentMethodDetailView.as_view(), name='payment-method-detail'),

    # Pay-Per-Call
    path('pay-per-call/authorize/', views.CallPreAuthorizationView.as_view(), name='pay-per-call-authorize'),
    path('pay-per-call/status/', views.CallAuthorizationDetailView.as_view(), name='pay-per-call-status'),
    path('pay-per-call/check-duration/', views.CallDurationCheckView.as_view(), name='pay-per-call-check-duration'),

    # Pay-Per-Text
    path('pay-per-text/authorize/', views.TextPreAuthorizationView.as_view(), name='pay-per-text-authorize'),
    path('pay-per-text/status/', views.TextPreAuthorizationView.as_view(), name='pay-per-text-status'),
    path('pay-per-text/settle/', views.SettleDailyTextView.as_view(), name='pay-per-text-settle'),
]

