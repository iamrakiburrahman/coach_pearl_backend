import random
from typing import Optional, Union
from django.db import transaction, IntegrityError
from django.db.models import QuerySet
from apps.accounts.models import User
from apps.groups.models import Group, AnonymousIdentity


def generate_public_number(group: Group, user: Optional[User] = None) -> int:
    """
    Generate a positive integer unique within the group and distinct from
    the user's numbers in other groups.
    """
    group_numbers = set(
        AnonymousIdentity.objects.filter(group=group).values_list('public_number', flat=True)
    )
    user_numbers = set()
    if user:
        user_numbers = set(
            AnonymousIdentity.objects.filter(user=user).values_list('public_number', flat=True)
        )
    unavailable = group_numbers | user_numbers

    min_val = 100
    max_val = max(999999, len(unavailable) * 10)
    for _ in range(100):
        candidate = random.randint(min_val, max_val)
        if candidate not in unavailable:
            return candidate

    return max(unavailable, default=99) + 1


import time
from django.db import transaction, IntegrityError, OperationalError


def get_or_create_anonymous_identity(user: User, group: Group) -> AnonymousIdentity:
    """
    Retrieve or create a persistent anonymous identity for a user within a group.
    Uses collision-safe retry logic and transaction handling for concurrency.
    """
    if not user or not group:
        raise ValueError("Both user and group are required to resolve an anonymous identity.")

    max_retries = 15
    for attempt in range(max_retries):
        try:
            # Check if identity already exists
            identity = AnonymousIdentity.objects.filter(group=group, user=user).first()
            if identity:
                return identity

            with transaction.atomic():
                # Double-check inside transaction/savepoint
                existing = AnonymousIdentity.objects.filter(group=group, user=user).first()
                if existing:
                    return existing

                candidate_number = generate_public_number(group=group, user=user)
                identity = AnonymousIdentity.objects.create(
                    group=group,
                    user=user,
                    public_number=candidate_number
                )
                return identity
        except (IntegrityError, OperationalError):
            time.sleep(0.05 * (attempt + 1))
            try:
                existing = AnonymousIdentity.objects.filter(group=group, user=user).first()
                if existing:
                    return existing
            except Exception:
                pass
            if attempt == max_retries - 1:
                raise

    raise RuntimeError("Failed to allocate an anonymous identity after maximum retries.")


def get_user_display_name(user: Optional[User]) -> str:
    """
    Resolve human-friendly display name for a real user.
    """
    if not user:
        return "Unknown"
    profile = getattr(user, 'profile', None)
    if profile and getattr(profile, 'full_name', None):
        return profile.full_name
    coach_profile = getattr(user, 'coach_profile', None)
    if coach_profile and getattr(coach_profile, 'name', None):
        return coach_profile.name
    if getattr(user, 'username', None):
        return user.username
    return getattr(user, 'email', 'Unknown')


def get_author_representation(
    user: Optional[User],
    group: Optional[Group],
    is_anonymous: bool
) -> dict:
    """
    Constructs backward-compatible author representation dictionary:
    {
        "display_name": "...",
        "is_anonymous": True/False
    }
    """
    if is_anonymous:
        if user and group:
            identity = None
            # Check if group identities were prefetched
            if hasattr(user, 'group_identities'):
                for ident in user.group_identities:
                    if ident.group_id == group.id:
                        identity = ident
                        break
            if not identity:
                identity = AnonymousIdentity.objects.filter(group=group, user=user).first()
            if not identity:
                identity = get_or_create_anonymous_identity(user=user, group=group)

            public_number = identity.public_number if identity else None
            display_name = f"Anonymous participant {public_number}" if public_number is not None else "Anonymous participant"
        else:
            # Legacy or detached anonymous record without user/group
            display_name = "Anonymous participant"

        return {
            "display_name": display_name,
            "is_anonymous": True
        }
    else:
        return {
            "display_name": get_user_display_name(user),
            "is_anonymous": False
        }


def resolve_group_for_comment(comment) -> Optional[Group]:
    """
    Resolves the group associated with a comment, avoiding redundant queries.
    """
    if hasattr(comment, '_group') and comment._group is not None:
        return comment._group

    post = getattr(comment, 'post', None)
    if not post:
        return None

    if hasattr(post, '_group') and post._group is not None:
        comment._group = post._group
        return post._group

    if hasattr(post, '_resolved_group_post') and post._resolved_group_post is not None:
        grp = post._resolved_group_post.group
        comment._group = grp
        return grp

    # Check prefetched group_posts
    group_posts = getattr(post, 'group_posts', None)
    if group_posts is not None:
        try:
            # If prefetched
            for gp in group_posts.all():
                comment._group = gp.group
                return gp.group
        except Exception:
            pass

    from apps.groups.models import GroupPost
    gp = GroupPost.objects.filter(post=post).select_related('group').first()
    if gp:
        comment._group = gp.group
        return gp.group

    return None
