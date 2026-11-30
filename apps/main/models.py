import uuid
from django.db import models
from django.conf import settings
from decimal import Decimal


class SiteSetting(models.Model):
    session_commision = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))
    call_commission_percentage = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))
    text_commission_percentage = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))
    support_email = models.EmailField(default='support@strongby2.com', blank=True)

    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Site Setting: Session {self.session_commision}%, Call {self.call_commission_percentage}%, Text {self.text_commission_percentage}%"

    def save(self, *args, **kwargs):
        if self.session_commision < 0 or self.session_commision > 100:
            raise ValueError("Session commission must be between 0 and 100.")
        if self.call_commission_percentage < 0 or self.call_commission_percentage > 100:
            raise ValueError("Call commission must be between 0 and 100.")
        if self.text_commission_percentage < 0 or self.text_commission_percentage > 100:
            raise ValueError("Text commission must be between 0 and 100.")
        super().save(*args, **kwargs)

    @classmethod
    def get_settings(cls):
        settings_instance, created = cls.objects.get_or_create(id=1)
        return settings_instance

class DailyWisdom(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='daily_wisdoms')
    content = models.TextField()
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'daily_wisdoms'
        indexes = [
            models.Index(fields=['is_active', 'created_at']),
        ]

    def __str__(self):
        return f"Wisdom {self.id} by {self.user.email}"


class NotificationSetting(models.Model):
    coach_message_received = models.BooleanField(default=True)
    daily_wisdom_drop = models.BooleanField(default=True)
    missed_session_alert = models.BooleanField(default=True)
    coach_bidding_alerts = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return "Notification Settings"

    @classmethod
    def get_settings(cls):
        settings_instance, created = cls.objects.get_or_create(id=1)
        return settings_instance


class Notification(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='notifications', null=True, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='created_notifications')
    title = models.CharField(max_length=255, default="Push Notification")
    body = models.TextField()
    poster = models.ImageField(upload_to='notification_posters/', blank=True, null=True)
    type = models.CharField(max_length=50)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'notifications'
        indexes = [
            models.Index(fields=['user', 'is_read', 'created_at']),
        ]

    def __str__(self):
        user_email = self.user.email if self.user else "Broadcast"
        return f"Notification for {user_email}: {self.title}"


class NotificationAttachment(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    notification = models.ForeignKey(Notification, on_delete=models.CASCADE, related_name='attachments')
    file = models.FileField(upload_to='notification_attachments/')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'notification_attachments'
        indexes = [
            models.Index(fields=['notification', 'created_at']),
        ]

    def __str__(self):
        return f"Attachment {self.id} for Notification {self.notification.id}"


class AdminNotification(models.Model):
    class NotificationType(models.TextChoices):
        SYSTEM = 'SYSTEM', 'System Alert'
        COACH_APPLICATION = 'COACH_APPLICATION', 'Coach Application'
        PAYOUT_REQUEST = 'PAYOUT_REQUEST', 'Payout Request'
        REPORT = 'REPORT', 'User Report'
        PAYMENT = 'PAYMENT', 'Payment Alert'
        USER = 'USER', 'User Event'
        SESSION = 'SESSION', 'Session Alert'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='admin_notifications',
        help_text="Target admin user, or NULL for broadcast to all admins"
    )
    title = models.CharField(max_length=255)
    message = models.TextField()
    notification_type = models.CharField(
        max_length=50,
        choices=NotificationType.choices,
        default=NotificationType.SYSTEM,
        help_text="Notification type used by dashboard to route/redirect to appropriate views"
    )
    target_id = models.CharField(
        max_length=255,
        blank=True,
        null=True,
        help_text="Optional ID of related entity (e.g., Coach ID, Report ID, Payout ID) for deep linking"
    )
    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text="Optional JSON payload for extra contextual data"
    )
    is_read = models.BooleanField(default=False)
    read_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'admin_notifications'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['recipient', 'is_read', 'created_at']),
            models.Index(fields=['notification_type', 'created_at']),
            models.Index(fields=['is_read', 'created_at']),
        ]

    def __str__(self):
        return f"[{self.notification_type}] {self.title} (Read: {self.is_read})"


class Report(models.Model):
    class TargetSource(models.TextChoices):
        USER = 'USER', 'User'
        COACH = 'COACH', 'Coach'
        POST = 'POST', 'Post'
        COMMENT = 'COMMENT', 'Comment'
        GROUP = 'GROUP', 'Group'
        OTHER = 'OTHER', 'Other'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    reporter = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='submitted_reports')
    reported_user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='received_reports', null=True, blank=True)
    target_source = models.CharField(max_length=50, choices=TargetSource.choices, default=TargetSource.USER, db_index=True)
    target_id = models.CharField(max_length=255, null=True, blank=True, db_index=True)
    reason = models.CharField(max_length=255)
    details = models.TextField(blank=True, null=True)
    status = models.CharField(max_length=50, default='PENDING')
    resolution_message = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        db_table = 'reports'
        indexes = [
            models.Index(fields=['reporter', 'created_at']),
            models.Index(fields=['reported_user', 'created_at']),
            models.Index(fields=['status']),
            models.Index(fields=['target_source', 'target_id']),
        ]

    def save(self, *args, **kwargs):
        reported_user_id = getattr(self, 'reported_user_id', None)
        if not self.target_source and reported_user_id:
            self.target_source = self.TargetSource.USER
        if not self.target_id and reported_user_id:
            self.target_id = str(reported_user_id)
        super().save(*args, **kwargs)

    def __str__(self):
        target_info = f"{self.target_source}:{self.target_id}" if self.target_source and self.target_id else (self.reported_user.email if self.reported_user else "N/A")
        return f"Report {self.id} against {target_info} by {self.reporter.email if self.reporter else 'Anonymous'}"

class Policy(models.Model):
    class PolicyType(models.TextChoices):
        TERMS = 'TERMS', 'Terms and Conditions'
        HELP = 'HELP', 'Help and Support'
        PRIVACY = 'PRIVACY', 'Privacy Policy'
        PAYMENT = 'PAYMENT', 'Payment terms and conditions'
        MEDICAL = 'MEDICAL', 'Medical Disclaimer'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    type = models.CharField(max_length=20, choices=PolicyType.choices)
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


class AppVerification(models.Model):
    class Platform(models.TextChoices):
        ANDROID = 'ANDROID', 'Android'
        IOS = 'IOS', 'iOS'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    platform = models.CharField(max_length=20, choices=Platform.choices, default=Platform.ANDROID)
    name = models.CharField(max_length=100, blank=True, help_text="Friendly label (e.g. Main Production App)")
    package_name = models.CharField(
        max_length=255,
        blank=True,
        help_text="Package name for Android (e.g. com.example.newproject) or Bundle ID for iOS"
    )
    fingerprints = models.TextField(
        blank=True,
        help_text="SHA-256 certificate fingerprints for Android (separated by commas or new lines)."
    )
    relation = models.CharField(
        max_length=255,
        blank=True,
        default="delegate_permission/common.handle_all_urls",
        help_text="Permission relation for Android (default: delegate_permission/common.handle_all_urls)"
    )
    team_id = models.CharField(
        max_length=50,
        blank=True,
        help_text="Apple Developer Team ID for iOS (e.g. 10-character Team ID)"
    )
    paths = models.CharField(
        max_length=255,
        blank=True,
        default="*",
        help_text="Supported paths for iOS Universal Links (comma separated, default: *)"
    )
    raw_json = models.JSONField(
        blank=True,
        null=True,
        help_text="Optional custom JSON payload. If provided, overrides auto-generated JSON for this record."
    )
    is_active = models.BooleanField(default=True, help_text="Whether this verification statement is active.")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'app_verifications'
        ordering = ['platform', '-created_at']

    def __str__(self):
        label = self.name or self.package_name or str(self.id)
        return f"{self.get_platform_display()} - {label}"

    def get_fingerprints_list(self) -> list[str]:
        if not self.fingerprints:
            return []
        import re
        parts = re.split(r'[\r\n,]+', self.fingerprints)
        return [p.strip() for p in parts if p.strip()]

    def get_paths_list(self) -> list[str]:
        if not self.paths:
            return ["*"]
        return [p.strip() for p in self.paths.split(',') if p.strip()]

