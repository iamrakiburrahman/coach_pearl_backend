from apps.accounts.models import User
from apps.friends.models import Friendship, Follow
from django.db import transaction
from django.db.models import Q
from apps.user.models import UserProfile
from django.utils import timezone
from typing import Any, Dict, Set


def get_blocked_user_ids(user: User) -> Set[Any]:
    """
    Get a set of all user IDs where either this user blocked them,
    or they blocked this user (bidirectional block isolation).
    """
    if not user or not getattr(user, 'is_authenticated', False):
        return set()

    blocked_tuples = Friendship.objects.filter(
        (Q(sender=user) | Q(receiver=user)) & Q(status=Friendship.FriendshipStatus.BLOCKED)
    ).values_list('sender_id', 'receiver_id')

    blocked_ids = set()
    user_id = user.id
    for s_id, r_id in blocked_tuples:
        if s_id == user_id:
            blocked_ids.add(r_id)
        else:
            blocked_ids.add(s_id)
    return blocked_ids


def get_users_blocked_by_me_ids(user: User) -> Set[Any]:
    """
    Get a set of user IDs that were explicitly blocked BY the given user.
    """
    if not user or not getattr(user, 'is_authenticated', False):
        return set()

    return set(Friendship.objects.filter(
        sender=user,
        status=Friendship.FriendshipStatus.BLOCKED
    ).values_list('receiver_id', flat=True))


def is_blocked_bidirectional(user1: User, user2: User) -> bool:
    """
    Check if there is an active block relationship between user1 and user2 in either direction.
    """
    if not user1 or not user2 or not getattr(user1, 'is_authenticated', False) or not getattr(user2, 'is_authenticated', False):
        return False
    if user1 == user2 or user1.id == user2.id:
        return False

    return Friendship.objects.filter(
        (Q(sender=user1, receiver=user2) | Q(sender=user2, receiver=user1)) &
        Q(status=Friendship.FriendshipStatus.BLOCKED)
    ).exists()


def get_friends(user):
    """
    Get a list of friends for the given user, excluding blocked users.

    Args:
        user (User): The user for whom to retrieve friends.
    """
    blocked_ids = get_blocked_user_ids(user)
    friendships = Friendship.objects.filter(
        (Q(sender=user) | Q(receiver=user)) & Q(status='ACCEPTED')
    ).exclude(
        Q(sender_id__in=blocked_ids) | Q(receiver_id__in=blocked_ids)
    ).select_related('sender', 'receiver')

    friends = []
    for friendship in friendships:
        if friendship.sender == user:
            friends.append(friendship.receiver)
        else:
            friends.append(friendship.sender)

    return friends

def get_followers(user):
    """
    Get a list of followers for the given user, excluding blocked users.

    Args:
        user (User): The user for whom to retrieve followers.
    """
    blocked_ids = get_blocked_user_ids(user)
    return User.objects.filter(
        following__following=user
    ).exclude(
        id__in=blocked_ids
    ).select_related('profile')

def get_following(user):
    """
    Get a list of users that the given user is following, excluding blocked users.

    Args:
        user (User): The user for whom to retrieve following users.
    """
    blocked_ids = get_blocked_user_ids(user)
    return User.objects.filter(
        followers__follower=user
    ).exclude(
        id__in=blocked_ids
    ).select_related('profile')

def get_friend_suggestions(user):
    """
    Get a list of friend suggestions for the given user, excluding blocked users.

    Args:
        user (User): The user for whom to retrieve friend suggestions.
    """
    friends = get_friends(user)
    friends_ids = [friend.id for friend in friends]
    blocked_ids = list(get_blocked_user_ids(user))

    # Exclude the user, current friends, blocked users, and pending requests
    suggestions = User.objects.exclude(
        Q(id__in=friends_ids + [user.id] + blocked_ids) |
        Q(role=User.Roles.ADMIN) |
        Q(sent_friendships__receiver=user, sent_friendships__status='PENDING') |
        Q(received_friendships__sender=user, received_friendships__status='PENDING') |
        Q(sent_friendships__receiver=user, sent_friendships__status='BLOCKED') |
        Q(received_friendships__sender=user, received_friendships__status='BLOCKED')
    ).filter(
        is_active=True
    ).select_related('profile').order_by('id')

    return suggestions

from typing import Any, Dict


def send_friend_request(sender: User, receiver: User) -> Dict[str, Any]:
    """
    Send a friend request from sender to receiver. If the request already exists,
    remove the request.

    Args:
        sender (User): The user sending the friend request.
        receiver (User): The user receiving the friend request.
    """
    if sender == receiver:
        return {
            "success": False,
            "message": "Cannot send a friend request to yourself."
        }

    if is_blocked_bidirectional(sender, receiver):
        return {
            "success": False,
            "message": "User is blocked."
        }

    existing_request = Friendship.objects.filter(
        (Q(sender=sender) & Q(receiver=receiver)) |
        (Q(sender=receiver) & Q(receiver=sender))
    ).first()

    if existing_request:
        if existing_request.status == Friendship.FriendshipStatus.ACCEPTED:
            return {
                "success": False,
                "message": "You are already friends."
            }
        if existing_request.status == Friendship.FriendshipStatus.BLOCKED:
            return {
                "success": False,
                "message": "User is blocked."
            }
        if existing_request.status == Friendship.FriendshipStatus.PENDING:
            remove_friend_request(existing_request)
            return {
                "success": True,
                "message": "Friend request removed successfully.",
                "action": "removed"
            }
        if existing_request.status == Friendship.FriendshipStatus.DECLINED:
            existing_request.delete()

    friendship = Friendship.objects.create(
        sender=sender,
        receiver=receiver,
        status=Friendship.FriendshipStatus.PENDING
    )
    add_follower(sender, receiver)  # Automatically add the sender as a follower of the receiver
    return {
        'friendship': friendship,
        "success": True,
        "message": "Friend request sent successfully.",
        "action": "created"
    }

def remove_friend_request(friendship: Friendship) -> None:
    """
    Remove a friend request.

    Args:
        friendship (Friendship): The friendship object representing the friend request.
    """
    if friendship.status != Friendship.FriendshipStatus.PENDING:
        raise ValueError("Friend request is not pending.")

    remove_follower(friendship.sender, friendship.receiver)
    friendship.delete()


def accept_friend_request(friendship):
    """
    Accept a friend request.

    Args:
        friendship (Friendship): The friendship object representing the friend request.
    """
    if friendship.status != 'PENDING':
        raise ValueError("Friend request is not pending.")

    friendship.status = 'ACCEPTED'
    friendship.accepted_at = timezone.now()
    friendship.save()

    add_follower(friendship.receiver, friendship.sender)  # Automatically add the receiver as a follower of the sender

    return {
        "success": True,
        "message": "Friend request accepted successfully.",
    }

def decline_friend_request(friendship):
    """
    Decline a friend request.

    Args:
        friendship (Friendship): The friendship object representing the friend request.
    """
    if friendship.status != 'PENDING':
        return {
            "success": False,
            "message": "Friend request is not pending.",
        }

    friendship.status = 'DECLINED'
    friendship.save()
    return {
        "success": True,
        "message": "Friend request declined successfully.",
    }

def block_user(sender, receiver):
    """
    Block a user. Ensures sender is the blocker, deletes any existing friendship,
    creates a BLOCKED status record, and cleans up follow relationships in both directions.

    Args:
        sender (User): The user who is blocking.
        receiver (User): The user being blocked.
    """
    if sender == receiver:
        raise ValueError("Cannot block yourself.")

    with transaction.atomic():
        Friendship.objects.filter(
            (Q(sender=sender) & Q(receiver=receiver)) |
            (Q(sender=receiver) & Q(receiver=sender))
        ).delete()

        Friendship.objects.create(
            sender=sender,
            receiver=receiver,
            status=Friendship.FriendshipStatus.BLOCKED
        )

        Follow.objects.filter(
            (Q(follower=sender, following=receiver)) |
            (Q(follower=receiver, following=sender))
        ).delete()

def unblock_user(sender, receiver):
    """
    Unblock a user. Only the user who initiated the block can unblock.

    Args:
        sender (User): The user who is unblocking.
        receiver (User): The user being unblocked.
    """
    friendship = Friendship.objects.filter(
        sender=sender,
        receiver=receiver,
        status=Friendship.FriendshipStatus.BLOCKED
    ).first()

    if not friendship:
        return {
            "success": False,
            "message": "Friendship does not exist or is not blocked.",
        }
    friendship.delete()
    return {
        "success": True,
        "message": "User unblocked successfully.",
    }

def remove_friend(user1, user2):
    """
    Remove a friend relationship between two users.

    Args:
        user1 (User): One of the users in the friendship.
        user2 (User): The other user in the friendship.
    """
    friendship = Friendship.objects.filter(
        (Q(sender=user1) & Q(receiver=user2)) |
        (Q(sender=user2) & Q(receiver=user1))
    ).first()

    if not friendship or friendship.status != 'ACCEPTED':
        return {
            "success": False,
            "message": "Friendship does not exist or is not accepted.",
        }

    friendship.delete()
    remove_follower(user1, user2)
    return {
        "success": True,
        "message": "Friendship removed successfully.",
    }

def add_follower(follower, following):
    """
    Add a follower relationship.

    Args:
        follower (User): The user who is following.
        following (User): The user being followed.
    """
    if follower == following:
        raise ValueError("Cannot follow yourself.")

    if is_blocked_bidirectional(follower, following):
        return {
            "success": False,
            "message": "User is blocked.",
        }

    existing_follow = Follow.objects.filter(
        follower=follower,
        following=following
    ).first()

    if existing_follow:
        return {
            "success": False,
            "message": "Follow relationship already exists.",
        }

    Follow.objects.create(
        follower=follower,
        following=following
    )
    return {
        "success": True,
        "message": "Follow relationship added successfully.",
    }

def remove_follower(follower, following):
    """
    Remove a follower relationship.

    Args:
        follower (User): The user who is following.
        following (User): The user being followed.
    """
    follow = Follow.objects.filter(
        follower=follower,
        following=following
    ).first()

    if not follow:
        return {
            "success": False,
            "message": "Follow relationship does not exist.",
        }

    follow.delete()

    return {
        "success": True,
        "message": "Follow relationship removed successfully.",
    }

