from django.urls import path
from . import views
from apps.main.views import (
    UserNotificationListView,
    UserNotificationUnreadCountView,
    UserNotificationDetailView,
    UserNotificationMarkReadView,
    UserNotificationBulkMarkReadView,
    UserNotificationBulkDeleteView,
)

urlpatterns = [
    path('', views.CoachListView.as_view(), name='coach-list'),
    path('onboarding/options/', views.OnboardingOptionsView.as_view(), name='onboarding-options'),
    path('profile/', views.CoachProfileView.as_view(), name='coach-profile'),
    path('profile/status/', views.CoachActiveStatusToggleView.as_view(), name='coach-profile-status'),
    path('profile/<uuid:id>/', views.CoachProfileDetailView.as_view(), name='coach-profile-detail'),
    path('profile/<uuid:id>/reviews/', views.CoachReviewListCreateView.as_view(), name='coach-review-list-create'),
    
    path('certifications/', views.CoachCertificationListCreateView.as_view(), name='coach-certification-list'),
    path('certifications/<uuid:id>/', views.CoachCertificationDestroyView.as_view(), name='coach-certification-detail'),
    
    path('availabilities/', views.AvailabilityListCreateView.as_view(), name='coach-availability-list'),
    path('availabilities/<uuid:id>/', views.AvailabilityDestroyView.as_view(), name='coach-availability-detail'),
    
    path('unavailabilities/', views.UnavailabilityListCreateView.as_view(), name='coach-unavailability-list'),
    path('unavailabilities/<uuid:id>/', views.UnavailabilityDestroyView.as_view(), name='coach-unavailability-detail'),
    
    path('sessions/upcoming/', views.UpcomingSessionsListView.as_view(), name='upcoming-sessions'),
    path('services/', views.ServiceListCreateView.as_view(), name='coach-service-list'),
    path('services/bulk/', views.ServiceBulkSaveView.as_view(), name='coach-service-bulk'),
    path('services/available-slots/', views.AvailableSlotsListView.as_view(), name='available-slots'),
    path('services/book/', views.BookServiceView.as_view(), name='book-service'),
    path('services/book/confirm/', views.ConfirmBookingPaymentView.as_view(), name='confirm-book-service'),
    path('services/<uuid:id>/', views.ServiceDestroyView.as_view(), name='coach-service-detail'),
    
    path('stats/earning/', views.CoachEarningStatsView.as_view(), name='coach-earning-stats'),
    path('stats/monthly-earning/', views.CoachMonthlyEarningView.as_view(), name='coach-monthly-earning'),
    path('connect-stripe/', views.ConnectStripeView.as_view(), name='coach-connect-stripe'),
    path('wallet/', views.CoachWalletView.as_view(), name='coach-wallet'),
    path('payout/request/', views.CoachPayoutRequestView.as_view(), name='coach-payout-request'),
    path('payout/history/', views.CoachPayoutHistoryView.as_view(), name='coach-payout-history'),
    path('sessions/<uuid:id>/complete/', views.CoachCompleteBookingView.as_view(), name='coach-complete-session'),
    path('sessions/<uuid:id>/join-session/', views.JoinBookingSessionView.as_view(), name='coach-join-session'),
    path('sessions/<uuid:id>/reschedule/', views.CoachRequestRescheduleSessionView.as_view(), name='coach-reschedule-session'),
    path('sessions/reschedule-requests/', views.CoachRescheduleRequestListView.as_view(), name='coach-reschedule-requests-list'),
    path('sessions/reschedule-requests/<uuid:id>/accept/', views.CoachAcceptRescheduleRequestView.as_view(), name='coach-accept-reschedule'),
    path('sessions/reschedule-requests/<uuid:id>/reject/', views.CoachRejectRescheduleRequestView.as_view(), name='coach-reject-reschedule'),
    path('sessions/reschedule-requests/<uuid:id>/cancel/', views.CoachCancelRescheduleRequestView.as_view(), name='coach-cancel-reschedule'),
    path('bidding/active/', views.ActiveBiddingSessionView.as_view(), name='coach-active-bidding'),
    path('bidding/bid/', views.CoachPlaceBidView.as_view(), name='coach-place-bid'),
    path('bidding/lottery/buy/', views.CoachBuyLotteryTicketsView.as_view(), name='coach-buy-lottery-tickets'),
    path('bidding/lottery/verify-purchase/', views.CoachVerifyLotteryPurchaseView.as_view(), name='coach-verify-lottery-purchase'),
    path('bidding/my-history/', views.CoachBiddingHistoryView.as_view(), name='coach-bidding-history'),
    path('featured/', views.FeaturedCoachesView.as_view(), name='featured-coaches'),
    path('cold-messages/credits/', views.CoachColdMessageCreditView.as_view(), name='coach-cold-message-credits'),
    path('credits/balance/', views.CoachColdMessageCreditView.as_view(), name='coach-credit-balance'),
    path('credits/packs/', views.CoachCreditPackListView.as_view(), name='coach-credit-packs'),
    path('credits/checkout/', views.CoachCreditCheckoutView.as_view(), name='coach-credit-checkout'),
    path('credits/confirm/', views.CoachCreditConfirmView.as_view(), name='coach-credit-confirm'),
    path('follow-ups/', views.CoachFollowUpListCreateView.as_view(), name='coach-follow-up-list-create'),
    path('follow-ups/options/', views.CoachFollowUpOptionsView.as_view(), name='coach-follow-up-options'),
    path('follow-ups/<uuid:id>/', views.CoachFollowUpDetailView.as_view(), name='coach-follow-up-detail'),

    # Notifications
    path('notifications/', UserNotificationListView.as_view(), name='coach-notifications-list'),
    path('notifications/unread-count/', UserNotificationUnreadCountView.as_view(), name='coach-notifications-unread-count'),
    path('notifications/mark-read/', UserNotificationBulkMarkReadView.as_view(), name='coach-notifications-bulk-mark-read'),
    path('notifications/bulk-delete/', UserNotificationBulkDeleteView.as_view(), name='coach-notifications-bulk-delete'),
    path('notifications/<uuid:pk>/', UserNotificationDetailView.as_view(), name='coach-notifications-detail'),
    path('notifications/<uuid:pk>/read/', UserNotificationMarkReadView.as_view(), name='coach-notifications-mark-read'),
]

