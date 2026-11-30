from django.urls import path
from . import views

urlpatterns = [
    # Core group endpoints
    path('', views.GroupListCreateView.as_view(), name='group-list-create'),
    path('<uuid:pk>/', views.GroupRetrieveUpdateDestroyView.as_view(), name='group-retrieve-update-destroy'),
    path('<uuid:pk>/join/', views.JoinGroupView.as_view(), name='group-join'),
    path('<uuid:pk>/leave/', views.LeaveGroupView.as_view(), name='group-leave'),
    path('<uuid:pk>/members/', views.GroupMembersListView.as_view(), name='group-members-list'),
    path('<uuid:group_id>/members/<uuid:user_id>/remove/', views.RemoveGroupMemberView.as_view(), name='group-member-remove'),
    path('<uuid:group_id>/admins/', views.GroupAdminListCreateView.as_view(), name='group-admin-list-create'),
    path('<uuid:group_id>/admins/<uuid:user_id>/', views.GroupAdminDetailView.as_view(), name='group-admin-detail'),
    path('<uuid:group_id>/join-requests/', views.GroupJoinRequestListView.as_view(), name='group-join-request-list'),
    path('<uuid:group_id>/join-requests/<uuid:pk>/accept/', views.AcceptGroupJoinRequestView.as_view(), name='group-join-request-accept'),
    path('<uuid:group_id>/join-requests/<uuid:pk>/decline/', views.DeclineGroupJoinRequestView.as_view(), name='group-join-request-decline'),


    # Group posts endpoints
    path('<uuid:group_id>/posts/', views.GroupPostListCreateView.as_view(), name='group-post-list-create'),
    path('posts/<uuid:pk>/', views.GroupPostRetrieveUpdateDestroyView.as_view(), name='group-post-retrieve-update-destroy'),

    # Group reports endpoints
    path('<uuid:group_id>/reports/', views.GroupReportListCreateView.as_view(), name='group-report-list-create'),
    path('reports/<uuid:pk>/resolve/', views.ResolveGroupReportView.as_view(), name='group-report-resolve'),

    # Invitations and friends endpoints
    path('<uuid:group_id>/friends-to-invite/', views.FriendsToInviteListView.as_view(), name='group-friends-to-invite'),
    path('<uuid:group_id>/invite/', views.InviteFriendToGroupView.as_view(), name='group-invite-friend'),
    path('invitations/', views.GroupInviteListView.as_view(), name='group-invite-list'),
    path('invitations/<uuid:pk>/accept/', views.AcceptGroupInviteView.as_view(), name='group-invite-accept'),
    path('invitations/<uuid:pk>/decline/', views.DeclineGroupInviteView.as_view(), name='group-invite-decline'),
]
