import uuid
from typing import Optional, Union
from django.db.models import QuerySet, Q
from django.utils import timezone
from rest_framework.exceptions import NotFound, PermissionDenied
from apps.accounts.models import User
from apps.friends.services.friends import get_friends, get_blocked_user_ids, is_blocked_bidirectional
from apps.social.models import Story


def get_my_stories(user: User) -> QuerySet[Story]:
    """
    Retrieve stories created by the authenticated user, ordered by creation date descending.
    """
    return Story.objects.filter(
        user=user
    ).select_related('user', 'user__profile', 'user__coach_profile').order_by('-created_at')


def get_friend_stories(user: User, include_expired: bool = False) -> QuerySet[Story]:
    """
    Retrieve stories from the user's friends, excluding blocked users.
    By default, only active (non-expired) stories are returned.
    """
    blocked_ids = get_blocked_user_ids(user)
    friends = get_friends(user)

    queryset = Story.objects.filter(
        user__in=friends,
        user__is_active=True
    ).exclude(
        Q(user__id__in=blocked_ids) |
        Q(user__profile__status='blocked') |
        Q(user__coach_profile__status='blocked')
    ).select_related('user', 'user__profile', 'user__coach_profile')

    if not include_expired:
        queryset = queryset.filter(expires_at__gt=timezone.now())

    return queryset.order_by('-created_at')


def get_story_by_id(story_id: Union[str, uuid.UUID], user: Optional[User] = None) -> Story:
    """
    Retrieve a specific story by its ID.
    If a user is provided, verify they have permission to access the story
    (either they are the owner or a non-blocked friend).
    """
    story = Story.objects.filter(id=story_id).select_related('user', 'user__profile', 'user__coach_profile').first()
    if not story:
        raise NotFound("No Story matches the given query.")

    if user and getattr(user, 'is_authenticated', False):
        if is_blocked_bidirectional(user, story.user):
            raise NotFound("No Story matches the given query.")

        # The user is the author or an accepted friend of the author
        if story.user != user:
            friends = get_friends(user)
            if story.user not in friends:
                raise NotFound("No Story matches the given query.")
    elif story.user != user:
        raise NotFound("No Story matches the given query.")

    return story
