import uuid
from django.db import models
from django.conf import settings
from .enums import (
    SupportGoal,
    RelationshipDuration,
    BreakupDuration,
    ContactStatus,
    MainStruggle,
    EmotionalState
)


class UserProfile(models.Model):
    class Genders(models.TextChoices):
        MALE = 'male', 'Male'
        FEMALE = 'female', 'Female'
        OTHER = 'other', 'Other'
    class AgeGroups(models.TextChoices):
        UNDER_18 = 'under_18', 'Under 18'
        AGE_18_24 = '18-24', '18-24'
        AGE_25_34 = '25-34', '25-34'
        AGE_35_44 = '35-44', '35-44'
        ABOVE_45 = '45+', '45+'
    class ProfileStatus(models.TextChoices):
        ACTIVE = 'active', 'Active'
        FLAGGED = 'flagged', 'Flagged'
        BLOCKED = 'blocked', 'Blocked'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='profile')
    full_name = models.CharField(max_length=255, blank=True, null=True)
    avatar = models.FileField(upload_to='avatars/', blank=True, null=True)
    bio = models.TextField(blank=True, null=True)
    gender = models.CharField(max_length=20, blank=True, null=True, choices=Genders.choices)
    age_group = models.CharField(max_length=50, blank=True, null=True, choices=AgeGroups.choices)
    profile_completed = models.BooleanField(default=False)
    status = models.CharField(max_length=20, choices=ProfileStatus.choices, default=ProfileStatus.ACTIVE)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'user_profiles'
        indexes = [
            models.Index(fields=['created_at']),
        ]

    def __str__(self):
        return f"Profile of {self.user.email}"

class Onboarding(models.Model):
    user_profile = models.OneToOneField(
        UserProfile,
        on_delete=models.CASCADE, 
        related_name='onboarding',
        blank=True, 
        null=True
    )
    support_goal = models.CharField(
        max_length=30,
        choices=SupportGoal.choices,
        blank=True,
        null=True
    )
    thoughts = models.TextField(blank=True, null=True)
    relationship_duration = models.CharField(
        max_length=20,
        choices=RelationshipDuration.choices,
        blank=True,
        null=True
    )
    breakup_duration = models.CharField(
        max_length=20,
        choices=BreakupDuration.choices,
        blank=True,
    )
    contact_status = models.CharField(
        max_length=20,
        choices=ContactStatus.choices,
        blank=True,
    )
    main_struggle = models.CharField(
        max_length=30,
        choices=MainStruggle.choices,
        blank=True,
        null=True
    )
    emotional_state = models.CharField(
        max_length=25,
        choices=EmotionalState.choices,
        blank=True,
        null=True
    )
    def is_complete(self):
        """Check if the onboarding process is complete"""
        required_fields = [
            self.support_goal,
            self.thoughts,
            self.relationship_duration,
            self.breakup_duration,
            self.contact_status,
            self.main_struggle,
            self.emotional_state
        ]
        return all(required_fields)

class Timer(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user_profile = models.ForeignKey(UserProfile, on_delete=models.CASCADE, related_name='timers')
    duration = models.IntegerField(default=0)
    completed = models.BooleanField(default=False)
    started_at = models.DateTimeField(blank=True, null=True)
    ended_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        db_table = 'timers'
        indexes = [
            models.Index(fields=['user_profile', 'completed']),
            models.Index(fields=['started_at']),
        ]

    def __str__(self):
        return f"Timer {self.id} for {self.user_profile.user.email}"


class Journal(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user_profile = models.ForeignKey(UserProfile, on_delete=models.CASCADE, related_name='journals')
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'journals'
        indexes = [
            models.Index(fields=['user_profile', 'created_at']),
        ]

    def __str__(self):
        return f"Journal {self.id} for {self.user_profile.user.email}"
