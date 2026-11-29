import uuid
from django.db import models
from django.conf import settings


class PrivacyLevel(models.TextChoices):
    PUBLIC = 'PUBLIC', 'Public'
    PRIVATE = 'PRIVATE', 'Private'
    SECRET = 'SECRET', 'Secret'

class Group(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='owned_groups', null=True, blank=True)
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True, null=True)
    cover_image = models.ImageField(upload_to='group_covers/', blank=True, null=True)
    privacy = models.CharField(max_length=50, default='PUBLIC')  # PUBLIC, PRIVATE, SECRET
    post_approval = models.BooleanField(default=False)
    member_count = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'groups'
        indexes = [
            models.Index(fields=['name']),
            models.Index(fields=['privacy']),
        ]

    def __str__(self):
        return self.name


class MembershipRole(models.TextChoices):
    OWNER = 'OWNER', 'Owner'
    ADMIN = 'ADMIN', 'Admin'
    MEMBER = 'MEMBER', 'Member'

class GroupMembership(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name='memberships')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='group_memberships')
    role = models.CharField(max_length=50, default=MembershipRole.MEMBER, choices=MembershipRole.choices)
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'group_memberships'
        constraints = [
            models.UniqueConstraint(fields=['group', 'user'], name='unique_group_membership')
        ]
        indexes = [
            models.Index(fields=['role']),
        ]

    def __str__(self):
        return f"{self.user.email} in {self.group.name} ({self.role})"


class GroupPost(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    post = models.ForeignKey('social.Post', on_delete=models.CASCADE, related_name='group_posts')
    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name='group_posts')
    is_approved = models.BooleanField(default=False)
    is_anonymous = models.BooleanField(default=False)

    class Meta:
        db_table = 'group_posts'
        constraints = [
            models.UniqueConstraint(fields=['post', 'group'], name='unique_group_post')
        ]

    def __str__(self):
        return f"Post {self.post_id} in Group {self.group.name}"


class AnonymousIdentity(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name='anonymous_identities')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='anonymous_identities')
    public_number = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'anonymous_identities'
        constraints = [
            models.UniqueConstraint(fields=['group', 'user'], name='unique_group_user_anonymous_identity'),
            models.UniqueConstraint(fields=['group', 'public_number'], name='unique_group_public_number_anonymous_identity'),
        ]
        indexes = [
            models.Index(fields=['group', 'user']),
            models.Index(fields=['group', 'public_number']),
        ]

    def __str__(self):
        return f"Anonymous participant {self.public_number} ({self.user_id} in {self.group.name})"


class GroupReport(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    reporter = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='submitted_group_reports')
    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name='reports')
    reported_user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='received_group_reports', null=True, blank=True)
    post = models.ForeignKey('social.Post', on_delete=models.SET_NULL, null=True, blank=True, related_name='group_reports')
    reason = models.CharField(max_length=255)
    details = models.TextField(blank=True, null=True)
    status = models.CharField(max_length=50, default='PENDING')
    resolution_message = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        db_table = 'group_reports'
        indexes = [
            models.Index(fields=['status']),
            models.Index(fields=['created_at']),
        ]

    def __str__(self):
        return f"Report on {self.group.name} by {self.reporter.email}"


class GroupInvite(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name='invites')
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='sent_group_invites')
    receiver = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='received_group_invites')
    status = models.CharField(max_length=50, default='PENDING')  # PENDING, ACCEPTED, DECLINED
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'group_invites'
        indexes = [
            models.Index(fields=['status']),
        ]

    def __str__(self):
        return f"Invite to {self.group.name} from {self.sender.email} to {self.receiver.email}"


class GroupJoinRequestStatus(models.TextChoices):
    PENDING = 'PENDING', 'Pending'
    ACCEPTED = 'ACCEPTED', 'Accepted'
    DECLINED = 'DECLINED', 'Declined'


class GroupJoinRequest(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name='join_requests')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='group_join_requests')
    status = models.CharField(
        max_length=50,
        choices=GroupJoinRequestStatus.choices,
        default=GroupJoinRequestStatus.PENDING
    )
    created_at = models.DateTimeField(auto_now_add=True)
    responded_at = models.DateTimeField(blank=True, null=True)
    responded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='responded_group_join_requests'
    )

    class Meta:
        db_table = 'group_join_requests'
        indexes = [
            models.Index(fields=['group', 'status']),
            models.Index(fields=['user', 'status']),
            models.Index(fields=['created_at']),
        ]

    def __str__(self):
        return f"Join request by {self.user.email} for {self.group.name} ({self.status})"

