import uuid
from typing import Optional, Union, Tuple
from django.db import transaction
from django.db.models import QuerySet, Q, Prefetch
from rest_framework.exceptions import NotFound, ValidationError, PermissionDenied
from django.utils import timezone
from apps.accounts.models import User
from apps.friends.services.friends import get_friends, get_blocked_user_ids, is_blocked_bidirectional
from apps.social.models import Post, Like, Comment
from apps.groups.models import GroupPost, GroupReport, AnonymousIdentity, MembershipRole
from apps.groups.services.anonymous import get_or_create_anonymous_identity


def is_user_group_admin_for_post(post: Post, user: Optional[User]) -> bool:
    """
    Returns True if `post` belongs to a Group and `user` is an OWNER or ADMIN of that group.
    """
    if not user or not getattr(user, 'is_authenticated', False):
        return False

    group_post = getattr(post, '_resolved_group_post', None)
    if not group_post:
        group_post = GroupPost.objects.filter(post=post).select_related('group').first()
    if not group_post or not group_post.group:
        return False

    group = group_post.group
    if group.owner_id == user.id:
        return True
    return group.memberships.filter(
        user=user, role__in=[MembershipRole.OWNER, MembershipRole.ADMIN]
    ).exists()


def delete_post(post: Post, user: User) -> None:
    """
    Deletes a post if `user` is the post author or an owner/admin of the group
    that contains the post. Auto-resolves any pending GroupReports linked to it.
    """
    is_author = post.user_id == user.id
    if not (is_author or is_user_group_admin_for_post(post, user)):
        raise PermissionDenied("You do not have permission to delete this post.")

    with transaction.atomic():
        GroupReport.objects.filter(
            post=post,
            status='PENDING'
        ).update(
            status='RESOLVED',
            resolution_message='Reported post deleted by group admin.',
            resolved_at=timezone.now()
        )
        post.delete()


def get_my_posts(user: User) -> QuerySet[Post]:
    return Post.objects.filter(
        user=user,
        group_posts__isnull=True
    ).select_related('user').prefetch_related('media').order_by('-created_at')


def get_friend_posts(user: User) -> QuerySet[Post]:
    blocked_ids = get_blocked_user_ids(user)
    friends = get_friends(user)
    return Post.objects.filter(
        user__in=friends,
        user__is_active=True,
        group_posts__isnull=True
    ).exclude(
        Q(user__id__in=blocked_ids) |
        Q(user__profile__status='blocked') |
        Q(user__coach_profile__status='blocked')
    ).select_related('user').prefetch_related('media').order_by('-created_at')


def get_global_posts(user: User) -> QuerySet[Post]:
    blocked_ids = get_blocked_user_ids(user)
    return Post.objects.filter(
        user__is_active=True,
        group_posts__isnull=True
    ).exclude(
        Q(user__id__in=blocked_ids) |
        Q(user__profile__status='blocked') |
        Q(user__coach_profile__status='blocked')
    ).select_related('user').prefetch_related('media').order_by('-created_at')


def get_post_by_id(post_id: Union[str, uuid.UUID], user: Optional[User] = None) -> Post:
    """
    Look up a Post by its direct ID or fallback to looking up via GroupPost ID.
    Raises NotFound (HTTP 404) if no Post is matched or if blocked.
    """
    post = Post.objects.filter(id=post_id).select_related('user').prefetch_related('group_posts__group').first()
    if not post:
        group_post = GroupPost.objects.filter(id=post_id).select_related('post', 'post__user', 'group').first()
        if group_post:
            post = group_post.post
            post._resolved_group_post = group_post

    if not post:
        raise NotFound("No Post matches the given query.")

    if user and getattr(user, 'is_authenticated', False):
        if post.user:
            if is_blocked_bidirectional(user, post.user):
                raise NotFound("No Post matches the given query.")
            if post.user != user:
                # Check if post author is active and not platform-blocked
                profile = getattr(post.user, 'profile', None)
                coach_profile = getattr(post.user, 'coach_profile', None)
                if not post.user.is_active or (profile and profile.status == 'blocked') or (coach_profile and coach_profile.status == 'blocked'):
                    raise NotFound("No Post matches the given query.")

    return post


def toggle_post_like(user: User, post_id: Union[str, uuid.UUID]) -> Tuple[bool, Post]:
    """
    Toggles the like state of a post for a given user.
    Returns a tuple (is_liked, post).
    """
    post = get_post_by_id(post_id, user=user)
    with transaction.atomic():
        like = Like.objects.filter(user=user, post=post).first()
        if like:
            like.delete()
            post.like_count = post.likes.count()
            post.save(update_fields=['like_count'])
            return False, post
        else:
            Like.objects.create(user=user, post=post)
            post.like_count = post.likes.count()
            post.save(update_fields=['like_count'])
            return True, post


def get_post_comments(post_id: Union[str, uuid.UUID], user: Optional[User] = None) -> QuerySet[Comment]:
    """
    Retrieves comments for a specific post, filtering out comments from blocked users.
    """
    post = get_post_by_id(post_id, user=user)
    group_post = getattr(post, '_resolved_group_post', None)
    if not group_post:
        group_post = GroupPost.objects.filter(post=post).select_related('group').first()
    group = group_post.group if group_post else None

    qs = Comment.objects.filter(post=post).select_related(
        'user', 'user__profile', 'user__coach_profile', 'parent'
    ).order_by('-created_at')

    if user and getattr(user, 'is_authenticated', False):
        blocked_ids = get_blocked_user_ids(user)
        if blocked_ids:
            qs = qs.exclude(
                Q(user__id__in=blocked_ids) |
                Q(user__profile__status='blocked') |
                Q(user__coach_profile__status='blocked')
            )

    if group:
        qs = qs.prefetch_related(
            Prefetch(
                'user__anonymous_identities',
                queryset=AnonymousIdentity.objects.filter(group=group),
                to_attr='group_identities'
            )
        )
    return qs


def create_post_comment(
    user: User,
    post_id: Union[str, uuid.UUID],
    content: str,
    parent_id: Optional[Union[str, uuid.UUID]] = None,
    is_anonymous: bool = False
) -> Comment:
    """
    Creates a new comment on a post and updates the post comment_count.
    Supports persistent anonymous identities for group posts.
    """
    if not content:
        raise ValidationError({"content": "This field is required."})

    post = get_post_by_id(post_id, user=user)
    parent = None
    if parent_id:
        parent = Comment.objects.filter(id=parent_id).select_related('user').first()
        if not parent:
            raise NotFound("No Comment matches the given query.")
        if is_blocked_bidirectional(user, parent.user):
            raise NotFound("No Comment matches the given query.")

    group_post = getattr(post, '_resolved_group_post', None)
    if not group_post:
        group_post = GroupPost.objects.filter(post=post).select_related('group').first()
    group = group_post.group if group_post else None

    if is_anonymous:
        if not group:
            raise ValidationError({"is_anonymous": "Anonymous comments are only supported in groups."})
        is_member = group.memberships.filter(user=user).exists()
        is_owner = group.owner == user
        if not (is_member or is_owner):
            raise PermissionDenied("Only group members can comment anonymously in this group.")

    with transaction.atomic():
        if is_anonymous and group:
            get_or_create_anonymous_identity(user=user, group=group)

        comment = Comment.objects.create(
            user=user,
            post=post,
            parent=parent,
            content=content,
            is_anonymous=is_anonymous
        )
        post.comment_count = post.comments.count()
        post.save(update_fields=['comment_count'])

    comment._group = group
    return comment


def get_comment_replies(parent_id: Union[str, uuid.UUID], user: Optional[User] = None) -> QuerySet[Comment]:
    """
    Retrieves replies to a specific parent comment, filtering out blocked users.
    """
    parent = Comment.objects.filter(id=parent_id).select_related('user', 'post', 'post__user').first()
    if not parent:
        raise NotFound("No Comment matches the given query.")
    if user and getattr(user, 'is_authenticated', False):
        if is_blocked_bidirectional(user, parent.user) or is_blocked_bidirectional(user, parent.post.user):
            raise NotFound("No Comment matches the given query.")

    post = parent.post
    group_post = getattr(post, '_resolved_group_post', None)
    if not group_post:
        group_post = GroupPost.objects.filter(post=post).select_related('group').first()
    group = group_post.group if group_post else None

    qs = Comment.objects.filter(parent=parent).select_related(
        'user', 'user__profile', 'user__coach_profile', 'parent'
    ).order_by('-created_at')

    if user and getattr(user, 'is_authenticated', False):
        blocked_ids = get_blocked_user_ids(user)
        if blocked_ids:
            qs = qs.exclude(
                Q(user__id__in=blocked_ids) |
                Q(user__profile__status='blocked') |
                Q(user__coach_profile__status='blocked')
            )

    if group:
        qs = qs.prefetch_related(
            Prefetch(
                'user__anonymous_identities',
                queryset=AnonymousIdentity.objects.filter(group=group),
                to_attr='group_identities'
            )
        )
    return qs


def create_comment_reply(
    user: User,
    parent_id: Union[str, uuid.UUID],
    content: str,
    is_anonymous: bool = False
) -> Comment:
    """
    Creates a reply to an existing comment and updates the post comment_count.
    Supports persistent anonymous identities for group posts.
    """
    if not content:
        raise ValidationError({"content": "This field is required."})

    parent = Comment.objects.filter(id=parent_id).select_related('post', 'user', 'post__user').first()
    if not parent:
        raise NotFound("No Comment matches the given query.")

    if is_blocked_bidirectional(user, parent.user) or is_blocked_bidirectional(user, parent.post.user):
        raise PermissionDenied("Cannot reply to a blocked user.")

    post = parent.post
    group_post = getattr(post, '_resolved_group_post', None)
    if not group_post:
        group_post = GroupPost.objects.filter(post=post).select_related('group').first()
    group = group_post.group if group_post else None

    if is_anonymous:
        if not group:
            raise ValidationError({"is_anonymous": "Anonymous comments are only supported in groups."})
        is_member = group.memberships.filter(user=user).exists()
        is_owner = group.owner == user
        if not (is_member or is_owner):
            raise PermissionDenied("Only group members can comment anonymously in this group.")

    with transaction.atomic():
        if is_anonymous and group:
            get_or_create_anonymous_identity(user=user, group=group)

        reply = Comment.objects.create(
            user=user,
            post=parent.post,
            parent=parent,
            content=content,
            is_anonymous=is_anonymous
        )
        post = parent.post
        post.comment_count = post.comments.count()
        post.save(update_fields=['comment_count'])

    reply._group = group
    return reply


def get_comment_by_id(comment_id: Union[str, uuid.UUID], user: Optional[User] = None) -> Comment:
    """
    Look up a Comment by its ID, checking for existence and block isolation.
    """
    comment = Comment.objects.filter(id=comment_id).select_related(
        'user', 'post', 'post__user', 'parent'
    ).first()
    if not comment:
        raise NotFound("No Comment matches the given query.")

    if user and getattr(user, 'is_authenticated', False):
        if is_blocked_bidirectional(user, comment.user) or is_blocked_bidirectional(user, comment.post.user):
            raise NotFound("No Comment matches the given query.")

    return comment


def delete_comment(comment: Comment, user: User) -> None:
    """
    Deletes a comment (and cascading replies) and updates post.comment_count.
    Allowed if the user is:
    - the author of the comment
    - the author of the post
    - the owner or admin of the group (if the post is a group post)
    """
    is_comment_author = comment.user_id == user.id
    is_post_author = comment.post.user_id == user.id

    if not (is_comment_author or is_post_author or is_user_group_admin_for_post(comment.post, user)):
        raise PermissionDenied("You do not have permission to delete this comment.")

    post = comment.post
    with transaction.atomic():
        comment.delete()
        post.comment_count = post.comments.count()
        post.save(update_fields=['comment_count'])

