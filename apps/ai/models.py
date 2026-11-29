import uuid
from django.db import models
from django.conf import settings
from django.core.validators import MinValueValidator, MaxValueValidator


class AIPersonalitySetting(models.Model):
    """
    Singleton model for AI Personality and Tone configuration.
    """
    tone = models.CharField(max_length=100, default='Empathetic')
    empathy_level = models.IntegerField(
        default=80,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
        help_text="Empathy percentage level between 0 and 100"
    )
    custom_instructions = models.TextField(blank=True, default='')
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'ai_personality_settings'
        verbose_name = 'AI Personality Setting'
        verbose_name_plural = 'AI Personality Settings'

    def __str__(self):
        return f"AI Personality: {self.tone} (Empathy: {self.empathy_level}%)"

    @classmethod
    def get_settings(cls):
        instance, _ = cls.objects.get_or_create(id=1)
        return instance


class AIQuickSetting(models.Model):
    """
    Singleton model for AI Quick Settings and daily wisdom production mode.
    """
    class DailyWisdomSource(models.TextChoices):
        MANUAL = 'MANUAL', 'Manual'
        AI_MODE = 'AI_MODE', 'AI Mode'

    daily_wisdom = models.BooleanField(
        default=True,
        help_text="Auto-generated daily wisdom toggle"
    )
    follow_up_milestone_messages = models.BooleanField(
        default=True,
        help_text="Follow up milestone messages (7, 14, 30, 60, 90 days)"
    )
    emotional_detection = models.BooleanField(
        default=True,
        help_text="Analyze patterns for emotional detection"
    )
    daily_wisdom_source = models.CharField(
        max_length=20,
        choices=DailyWisdomSource.choices,
        default=DailyWisdomSource.MANUAL,
        help_text="Source mode for daily quotes production (Manual vs AI Mode)"
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'ai_quick_settings'
        verbose_name = 'AI Quick Setting'
        verbose_name_plural = 'AI Quick Settings'

    def __str__(self):
        return f"AI Quick Settings (Source: {self.daily_wisdom_source})"

    @classmethod
    def get_settings(cls):
        instance, _ = cls.objects.get_or_create(id=1)
        return instance


class DailyWisdomQuote(models.Model):
    """
    Manually created daily wisdom quotes for specific dates.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    date = models.DateField(unique=True, db_index=True)
    quote = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'ai_daily_wisdom_quotes'
        ordering = ['-date']
        indexes = [
            models.Index(fields=['date']),
        ]

    def __str__(self):
        return f"Quote for {self.date}: {self.quote[:40]}..."


class MilestoneDay(models.Model):
    """
    Milestone day quotes (e.g. Day 3, Day 7, Day 14, etc.).
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    day = models.PositiveIntegerField(unique=True, db_index=True)
    quote = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'ai_milestone_days'
        ordering = ['day']
        indexes = [
            models.Index(fields=['day']),
        ]

    def __str__(self):
        return f"Day {self.day} Milestone: {self.quote[:40]}..."


class AITriggerLog(models.Model):
    """
    Log of AI trigger executions for performance and usage metrics.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='ai_trigger_logs'
    )
    trigger_type = models.CharField(max_length=100, default='general', db_index=True)
    is_success = models.BooleanField(default=True, db_index=True)
    response_time_seconds = models.FloatField(
        default=0.0,
        help_text="Response time in seconds (e.g., 1.2s)"
    )
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = 'ai_trigger_logs'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['created_at', 'is_success']),
            models.Index(fields=['trigger_type', 'created_at']),
        ]

    def __str__(self):
        status_str = "SUCCESS" if self.is_success else "FAILED"
        return f"AI Trigger [{self.trigger_type}] {status_str} at {self.created_at}"


class AIRule(models.Model):
    """
    Active AI system rules and automations.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    rule_type = models.CharField(max_length=100, default='automation')
    is_active = models.BooleanField(default=True, db_index=True)
    description = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'ai_rules'
        ordering = ['name']

    def __str__(self):
        return f"Rule: {self.name} ({'Active' if self.is_active else 'Inactive'})"


class AIReport(models.Model):
    """
    Report generated automatically by AI when monitoring platform activity (e.g. posts, comments, messages).
    """
    class UserType(models.TextChoices):
        USER = 'user', 'User'
        COACH = 'coach', 'Coach'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='ai_reports'
    )
    user_type = models.CharField(
        max_length=20,
        choices=UserType.choices,
        default=UserType.USER,
        db_index=True
    )
    message = models.TextField(help_text="AI-generated message explaining the report infraction")
    reported_item_type = models.CharField(
        max_length=50,
        blank=True,
        null=True,
        help_text="Type of content reported (e.g. post, comment, message)"
    )
    reported_item_id = models.CharField(
        max_length=255,
        blank=True,
        null=True,
        help_text="Identifier of the reported content"
    )
    is_resolved = models.BooleanField(default=False, db_index=True)
    is_warned = models.BooleanField(default=False, db_index=True)
    is_blocked = models.BooleanField(default=False, db_index=True)
    resolution_note = models.TextField(blank=True, null=True, help_text="Admin resolution note")
    resolved_at = models.DateTimeField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'ai_reports'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', 'created_at']),
            models.Index(fields=['user_type', 'created_at']),
            models.Index(fields=['is_resolved', 'created_at']),
        ]

    def __str__(self):
        return f"AI Report on {self.user.email} ({self.user_type}): {self.message[:35]}"

