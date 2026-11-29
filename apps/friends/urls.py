from django.urls import path
from . import views

urlpatterns = [
    path('', views.FriendsListView.as_view(), name='friends-list'),
    path('suggestions/', views.FriendSuggestionsView.as_view(), name='friend-suggestions'),
    path('requests/', views.FriendRequestListView.as_view(), name='friend-requests'),
    path('request/', views.FriendRequestView.as_view(), name='friend-request'),
    path('request/<uuid:pk>/accept/', views.AcceptFriendRequestView.as_view(), name='accept-friend-request'),
    path('request/<uuid:pk>/decline/', views.DeclineFriendRequestView.as_view(), name='decline-friend-request'),
    # path('request/<uuid:pk>/remove/', views.RemoveFriendView.as_view(), name='remove-friend'),
    path('followers/', views.FollowersListView.as_view(), name='followers-list'),
    path('following/', views.FollowingListView.as_view(), name='following-list'),
    path('follow/', views.FollowView.as_view(), name='follow'),
    path('unfollow/', views.UnfollowView.as_view(), name='unfollow'),
    path('remove-follower/', views.RemoveFollowerView.as_view(), name='remove-follower'),
    path('unfriend/', views.UnfriendView.as_view(), name='unfriend'),
    path('block/', views.BlockUserView.as_view(), name='block-user'),
    path('unblock/', views.UnblockUserView.as_view(), name='unblock-user'),
    path('blocked/', views.BlockedUsersListView.as_view(), name='blocked-users-list')
]
