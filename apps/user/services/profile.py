from typing import Any, Dict
from apps.accounts.models import User
from apps.user.models import UserProfile
from apps.accounts.services.profile import is_profile_complete


def get_or_create_user_profile(user: User) -> UserProfile:
    """
    Retrieve or create the UserProfile for a given user.
    """
    profile, _ = UserProfile.objects.get_or_create(user=user)
    return profile


def update_user_profile(profile: UserProfile, data: Dict[str, Any]) -> UserProfile:
    """
    Update user profile with validated data and sync completion status.
    """
    for attr, value in data.items():
        setattr(profile, attr, value)

    # Check and update profile completion
    profile.profile_completed = is_profile_complete(profile.user)
    profile.save()
    return profile
