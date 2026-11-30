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
    path('profile/', views.UserProfileView.as_view(), name='user-profile'),
    path('onboarding/', views.UserOnboardingView.as_view(), name='onboarding'),
    path('home/', views.HomeAPIView.as_view(), name='home'),
    path('reset-timer/', views.ResetTimerView.as_view(), name='reset-timer'),
    path('journals/', views.JournalListCreateView.as_view(), name='journals'),
    path('journals/<uuid:id>/', views.JournalRetrieveUpdateDestroyView.as_view(), name='journal-detail'),
    path('sessions/', views.UserSessionsListView.as_view(), name='user-sessions'),
    path('sessions/upcoming/', views.UserSessionsListView.as_view(), {'filter': 'upcoming'}, name='user-upcoming-sessions'),
    path('sessions/<uuid:id>/cancel/', views.CancelBookingSessionView.as_view(), name='user-cancel-session'),
    path('sessions/<uuid:id>/reschedule/', views.RequestRescheduleSessionView.as_view(), name='user-reschedule-session'),
    path('sessions/reschedule-requests/', views.UserRescheduleRequestListView.as_view(), name='user-reschedule-requests-list'),
    path('sessions/reschedule-requests/<uuid:id>/accept/', views.UserAcceptRescheduleRequestView.as_view(), name='user-accept-reschedule-request'),
    path('sessions/reschedule-requests/<uuid:id>/reject/', views.UserRejectRescheduleRequestView.as_view(), name='user-reject-reschedule-request'),
    path('sessions/reschedule-requests/<uuid:id>/cancel/', views.UserCancelRescheduleRequestView.as_view(), name='user-cancel-reschedule-request'),
    path('sessions/<uuid:id>/join-session/', views.JoinBookingSessionView.as_view(), name='user-join-session'),

    # Notifications
    path('notifications/', UserNotificationListView.as_view(), name='user-notifications-list'),
    path('notifications/unread-count/', UserNotificationUnreadCountView.as_view(), name='user-notifications-unread-count'),
    path('notifications/mark-read/', UserNotificationBulkMarkReadView.as_view(), name='user-notifications-bulk-mark-read'),
    path('notifications/bulk-delete/', UserNotificationBulkDeleteView.as_view(), name='user-notifications-bulk-delete'),
    path('notifications/<uuid:pk>/', UserNotificationDetailView.as_view(), name='user-notifications-detail'),
    path('notifications/<uuid:pk>/read/', UserNotificationMarkReadView.as_view(), name='user-notifications-mark-read'),
]


