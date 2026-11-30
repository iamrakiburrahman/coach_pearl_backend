import uuid
from django.db import models
from django.conf import settings
from django.utils import timezone

class Conversation(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    type = models.CharField(max_length=50, default='DIRECT')  # DIRECT, GROUP
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='created_conversations')
    is_free_for_seeker = models.BooleanField(default=False)
    free_toggled_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'conversations'

    def __str__(self):
        return f"Conversation {self.id} ({self.type})"


class ConversationParticipant(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name='participants')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='conversation_memberships')

    class Meta:
        db_table = 'conversation_participants'
        constraints = [
            models.UniqueConstraint(fields=['conversation', 'user'], name='unique_conversation_participant')
        ]

    def __str__(self):
        return f"{self.user.email} in Conversation {self.conversation.id}"


class ConversationMessage(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name='messages')
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='sent_messages')
    message = models.TextField()
    message_type = models.CharField(max_length=50, default='TEXT')  # TEXT, IMAGE, FILE
    attachment = models.CharField(max_length=255, blank=True, null=True)
    is_seen = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'conversation_messages'
        indexes = [
            models.Index(fields=['conversation', 'created_at']),
        ]

    def __str__(self):
        return f"Message {self.id} by {self.sender.email} in {self.conversation.id}"


class Call(models.Model):
    class CallType(models.TextChoices):
        AUDIO = 'AUDIO', 'Audio'
        VIDEO = 'VIDEO', 'Video'

    class CallStatus(models.TextChoices):
        RINGING = 'RINGING', 'Ringing'
        ACCEPTED = 'ACCEPTED', 'Accepted'
        DECLINED = 'DECLINED', 'Declined'
        CANCELLED = 'CANCELLED', 'Cancelled'
        COMPLETED = 'COMPLETED', 'Completed'
        BUSY = 'BUSY', 'Busy'
        MISSED = 'MISSED', 'Missed'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name='calls')
    caller = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='initiated_calls')
    receiver = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='received_calls')
    type = models.CharField(max_length=50, choices=CallType.choices, default=CallType.AUDIO)
    status = models.CharField(max_length=50, choices=CallStatus.choices, default=CallStatus.RINGING)
    channel_name = models.CharField(max_length=255, blank=True, null=True)
    started_at = models.DateTimeField(blank=True, null=True)
    ended_at = models.DateTimeField(blank=True, null=True)
    duration_seconds = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'calls'
        indexes = [
            models.Index(fields=['conversation', 'started_at']),
            models.Index(fields=['caller', 'status']),
            models.Index(fields=['receiver', 'status']),
        ]

    def __str__(self):
        return f"Call {self.id} ({self.type}, {self.status}) Caller: {self.caller.email}, Receiver: {self.receiver.email}"

    def compute_duration(self) -> int:
        if self.started_at and self.ended_at and self.ended_at >= self.started_at:
            self.duration_seconds = int((self.ended_at - self.started_at).total_seconds())
        return self.duration_seconds

