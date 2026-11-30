from django.urls import path
from . import views

urlpatterns = [
    path('conversations/', views.ConversationListView.as_view(), name='conversation-list'),
    path('conversations/credit-check/<uuid:recipient_id>/', views.CoachMessageCreditCheckView.as_view(), name='conversation-credit-check'),
    path('conversations/toggle-free/', views.ToggleConversationFreeView.as_view(), name='conversation-toggle-free-by-recipient'),
    path('conversations/<uuid:conversation_id>/', views.ConversationDetailView.as_view(), name='conversation-detail'),
    path('conversations/<uuid:conversation_id>/messages/', views.MessageListView.as_view(), name='message-list'),
    path('conversations/<uuid:conversation_id>/toggle-free/', views.ToggleConversationFreeView.as_view(), name='conversation-toggle-free'),
    path('conversations/<uuid:conversation_id>/seen/', views.MarkAsSeenView.as_view(), name='mark-as-seen'),
    path('calls/', views.CallHistoryView.as_view(), name='call-history'),
    path('calls/<uuid:id>/', views.CallDetailView.as_view(), name='call-detail'),
    path('online-friends/', views.OnlineFriendsListView.as_view(), name='online-friends'),
]

