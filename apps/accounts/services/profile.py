from apps.accounts.models import User
from apps.user.models import Onboarding
from apps.friends.models import Friendship
from django.db.models import Count, Q
from apps.friends.services.friends import get_friends, get_followers, get_following

def is_profile_complete(user: User) -> bool:
    """
    Check if the user's profile is complete.
    """
    if user.role == 'coach':
        try:
            coach_profile = user.coach_profile
        except (AttributeError, Exception):
            coach_profile = None
        if not coach_profile:
            return False
        return coach_profile.profile_completed

    try:
        user_profile = user.profile
    except (AttributeError, Exception):
        user_profile = None

    if not user_profile:
        return False
    try:
        onboarding = user_profile.onboarding
    except (AttributeError, Exception):
        onboarding = None
    if not onboarding:
        return False
    if not onboarding.is_complete():
        return False
    return all([user_profile.full_name, user_profile.age_group, user_profile.gender, onboarding.is_complete()])


def get_profile_stats(user: User) -> dict:
    """
    Get the user's profile statistics.
    """
    posts = user.posts.count() if hasattr(user, 'posts') else 0
    friends = len(get_friends(user))
    followers = get_followers(user).count() if hasattr(user, 'followers') else 0
    following = get_following(user).count() if hasattr(user, 'following') else 0
    return {
        "posts": posts,
        "friends": friends,
        "followers": followers,
        "following": following,
    }
