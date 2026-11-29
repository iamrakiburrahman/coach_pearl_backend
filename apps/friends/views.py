from typing import Any
from django.core.exceptions import ValidationError
from rest_framework import status
from rest_framework.generics import ListCreateAPIView, ListAPIView, GenericAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from apps.friends.models import Friendship
from django.db.models import Q
from apps.user.paginations import DefaultPagination
from apps.user.serializers import UserProfileSerializer
from apps.accounts.models import User
from .serializers import FriendshipSerializer, FriendSuggestionSerializer
from .services.friends import (
    get_friend_suggestions,
    send_friend_request,
    accept_friend_request,
    remove_friend,
    get_friends,
    get_followers,
    get_following,
    decline_friend_request,
    add_follower,
    remove_follower,
    block_user,
    unblock_user
)

class FriendsListView(ListCreateAPIView):
    """
    API view to retrieve a list of friends for the authenticated user.
    """
    permission_classes = [IsAuthenticated]
    pagination_class = DefaultPagination  # Use the default pagination class
    serializer_class = FriendshipSerializer

    def get_queryset(self):
        user = self.request.user
        return Friendship.objects.filter(
            (Q(sender=user) | Q(receiver=user)) & Q(status='ACCEPTED')
        ).select_related('sender', 'receiver').order_by('-created_at')
    
    def perform_create(self, serializer):
        """
        Override the perform_create method to set the sender as the authenticated user.
        """
        serializer.save(sender=self.request.user)

class FriendSuggestionsView(ListAPIView):
    """
    API view to retrieve a list of friend suggestions for the authenticated user.
    """
    permission_classes = [IsAuthenticated]
    pagination_class = DefaultPagination 
    serializer_class = FriendSuggestionSerializer

    def get_queryset(self):
        user = self.request.user
        return get_friend_suggestions(user)

class FriendRequestView(GenericAPIView):
    """
    API view to handle sending, accepting, declining, and removing friend requests.
    """
    permission_classes = [IsAuthenticated]
    serializer_class = FriendshipSerializer

    def post(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        """
        Handle sending a friend request or removing it if it already exists.
        """
        receiver_id = request.data.get('receiver_id')
        if not receiver_id:
            return Response({"error": "Receiver ID is required."}, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            receiver = User.objects.get(id=receiver_id)
        except (User.DoesNotExist, ValueError, ValidationError):
            return Response({"error": "Receiver not found."}, status=status.HTTP_404_NOT_FOUND)
        
        result = send_friend_request(request.user, receiver)
        if result['success']:
            response_status = status.HTTP_200_OK if result.get('action') == 'removed' else status.HTTP_201_CREATED
            return Response({"message": result['message']}, status=response_status)
        else:
            return Response({"message": result['message']}, status=status.HTTP_400_BAD_REQUEST)

class FriendRequestListView(ListAPIView):
    """
    API view to retrieve a list of friend requests for the authenticated user.
    """
    permission_classes = [IsAuthenticated]
    pagination_class = DefaultPagination 
    serializer_class = FriendshipSerializer

    def get_queryset(self):
        user = self.request.user
        return Friendship.objects.filter(
            receiver=user, status='PENDING'
        ).select_related('sender').order_by('-created_at')

class AcceptFriendRequestView(GenericAPIView):
    """
    API view to handle accepting a friend request.
    """
    permission_classes = [IsAuthenticated]
    serializer_class = FriendshipSerializer

    def post(self, request, *args, **kwargs):
        """
        Handle accepting a friend request.
        """
        friendship_id = kwargs.get('pk')
        try:
            friendship = Friendship.objects.get(id=friendship_id, receiver=request.user, status='PENDING')
        except Friendship.DoesNotExist:
            return Response({"error": "Friend request not found."}, status=404)
        
        result = accept_friend_request(friendship)
        if result['success']:
            return Response({"message": result['message']}, status=200)
        else:
            return Response({"message": result['message']}, status=400)

class DeclineFriendRequestView(GenericAPIView):
    """
    API view to handle declining a friend request.
    """
    permission_classes = [IsAuthenticated]
    serializer_class = FriendshipSerializer

    def post(self, request, *args, **kwargs):
        """
        Handle declining a friend request.
        """
        friendship_id = kwargs.get('pk')
        try:
            friendship = Friendship.objects.get(id=friendship_id, receiver=request.user, status='PENDING')
        except Friendship.DoesNotExist:
            return Response({"error": "Friend request not found."}, status=404)
        
        result = decline_friend_request(friendship)
        if result['success']:
            return Response({"message": result['message']}, status=200)
        else:
            return Response({"message": result['message']}, status=400)

class FollowersListView(ListAPIView):
    """
    API view to retrieve a list of followers for the authenticated user.
    """
    permission_classes = [IsAuthenticated]
    pagination_class = DefaultPagination 
    serializer_class = FriendSuggestionSerializer

    def get_queryset(self):
        user = self.request.user
        return get_followers(user)

class FollowingListView(ListAPIView):
    """
    API view to retrieve a list of users the authenticated user is following.
    """
    permission_classes = [IsAuthenticated]
    pagination_class = DefaultPagination 
    serializer_class = FriendSuggestionSerializer

    def get_queryset(self):
        user = self.request.user
        return get_following(user)

class FollowView(GenericAPIView):
    """
    API view to handle adding a follower.
    """
    permission_classes = [IsAuthenticated]
    serializer_class = FriendSuggestionSerializer

    def post(self, request, *args, **kwargs):
        """
        Handle adding a follower.
        """
        following_id = request.data.get('following_id')
        if not following_id:
            return Response({"error": "Following ID is required."}, status=400)
        
        following = User.objects.get(id=following_id)
        result = add_follower(request.user, following)
        if result['success']:
            return Response({"message": result['message']}, status=201)
        else:
            return Response({"message": result['message']}, status=400)

class UnfollowView(GenericAPIView):
    """
    API view to handle removing a follower.
    """
    permission_classes = [IsAuthenticated]
    serializer_class = FriendSuggestionSerializer

    def post(self, request, *args, **kwargs):
        """
        Handle removing a follower.
        """
        following_id = request.data.get('following_id')
        if not following_id:
            return Response({"error": "Following ID is required."}, status=400)
        
        following = User.objects.get(id=following_id)
        result = remove_follower(request.user, following)
        if result['success']:
            return Response({"message": result['message']}, status=200)
        else:
            return Response({"message": result['message']}, status=400)

class UnfriendView(GenericAPIView):
    """
    API view to handle removing a friend.
    """
    permission_classes = [IsAuthenticated]
    serializer_class = FriendshipSerializer

    def post(self, request, *args, **kwargs):
        """
        Handle removing a friend.
        """
        friend_id = request.data.get('friend_id')
        if not friend_id:
            return Response({"error": "Friend ID is required."}, status=400)
        
        friend = User.objects.get(id=friend_id)
        result = remove_friend(request.user, friend)
        if result['success']:
            return Response({"message": result['message']}, status=200)
        else:
            return Response({"message": result['message']}, status=400)

class BlockUserView(GenericAPIView):
    """
    API view to handle blocking a user.
    """
    permission_classes = [IsAuthenticated]
    serializer_class = FriendSuggestionSerializer

    def post(self, request, *args, **kwargs):
        """
        Handle blocking a user.
        """
        block_user_id = request.data.get('block_user_id')
        if not block_user_id:
            return Response({"error": "Block User ID is required."}, status=400)
        
        try:
            target_user = User.objects.get(id=block_user_id)
        except User.DoesNotExist:
            return Response({"error": "User not found."}, status=404)

        try:
            block_user(request.user, target_user)
            return Response({"message": "User blocked successfully."}, status=200)
        except ValueError as e:
            return Response({"error": str(e)}, status=400)

class UnblockUserView(GenericAPIView):
    """
    API view to handle unblocking a user.
    """
    permission_classes = [IsAuthenticated]
    serializer_class = FriendSuggestionSerializer

    def post(self, request, *args, **kwargs):
        """
        Handle unblocking a user.
        """
        unblock_user_id = request.data.get('unblock_user_id')
        if not unblock_user_id:
            return Response({"error": "Unblock User ID is required."}, status=400)
        
        try:
            target_user = User.objects.get(id=unblock_user_id)
        except User.DoesNotExist:
            return Response({"error": "User not found."}, status=404)

        result = unblock_user(request.user, target_user)
        if result['success']:
            return Response({"message": result['message']}, status=200)
        else:
            return Response({"error": result['message']}, status=400)

class BlockedUsersListView(ListAPIView):
    """
    API view to retrieve a list of users blocked by the authenticated user.
    Only the blocker can see the users they have blocked.
    """
    permission_classes = [IsAuthenticated]
    pagination_class = DefaultPagination 
    serializer_class = FriendSuggestionSerializer

    def get_queryset(self):
        user = self.request.user
        from .services.friends import get_users_blocked_by_me_ids
        blocked_ids = get_users_blocked_by_me_ids(user)
        return User.objects.filter(id__in=blocked_ids).select_related('profile').order_by('id')

class RemoveFollowerView(GenericAPIView):
    """
    API view to handle removing a follower.
    """
    permission_classes = [IsAuthenticated]
    serializer_class = FriendSuggestionSerializer

    def post(self, request, *args, **kwargs):
        """
        Handle removing a follower.
        """
        follower_id = request.data.get('follower_id')
        if not follower_id:
            return Response({"error": "Follower ID is required."}, status=400)
        
        follower = User.objects.get(id=follower_id)
        result = remove_follower(follower, request.user)
        if result['success']:
            return Response({"message": result['message']}, status=200)
        else:
            return Response({"message": result['message']}, status=400)
