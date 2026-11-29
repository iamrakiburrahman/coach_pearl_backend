from django.urls import path
from . import views

urlpatterns = [
    path('reports/', views.ReportCreateView.as_view(), name='report-create'),
    path('policies/', views.PolicyListView.as_view(), name='policy-list'),
    path('policies/<str:policy_type>/', views.PolicyDetailView.as_view(), name='policy-detail'),

    # Notifications for Users & Coaches
    path('notifications/', views.UserNotificationListView.as_view(), name='app-notifications-list'),
    path('notifications/unread-count/', views.UserNotificationUnreadCountView.as_view(), name='app-notifications-unread-count'),
    path('notifications/mark-read/', views.UserNotificationBulkMarkReadView.as_view(), name='app-notifications-bulk-mark-read'),
    path('notifications/bulk-delete/', views.UserNotificationBulkDeleteView.as_view(), name='app-notifications-bulk-delete'),
    path('notifications/<uuid:pk>/', views.UserNotificationDetailView.as_view(), name='app-notifications-detail'),
    path('notifications/<uuid:pk>/read/', views.UserNotificationMarkReadView.as_view(), name='app-notifications-mark-read'),
]
