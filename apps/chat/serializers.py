from rest_framework import serializers
from django.contrib.auth import get_user_model
from .models import Conversation, ConversationParticipant, ConversationMessage, Call
from django.conf import settings
import os
from apps.accounts.utils import build_absolute_avatar_url

User = get_user_model()


class SimpleParticipantSerializer(serializers.ModelSerializer):
    id = serializers.CharField(read_only=True)
    full_name = serializers.SerializerMethodField()
    avatar = serializers.SerializerMethodField()
    per_text_rate = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ['id', 'email', 'role', 'full_name', 'avatar', 'per_text_rate', 'is_online', 'last_online']

    def get_per_text_rate(self, obj):
        if obj.role == 'coach':
            coach_profile = getattr(obj, 'coach_profile', None)
            if coach_profile and coach_profile.per_text_rate is not None:
                return str(coach_profile.per_text_rate)
        return None

    def get_full_name(self, obj):
        if obj.role == 'coach':
            coach_profile = getattr(obj, 'coach_profile', None)
            return coach_profile.name if coach_profile else None
        else:
            profile = getattr(obj, 'profile', None)
            return profile.full_name if profile else None

    def _build_absolute_avatar_url(self, avatar):
        return build_absolute_avatar_url(avatar, self.context)

    def get_avatar(self, obj):
        if obj.role == 'coach':
            coach_profile = getattr(obj, 'coach_profile', None)
            avatar = coach_profile.avatar if coach_profile else None
        else:
            profile = getattr(obj, 'profile', None)
            avatar = profile.avatar if profile else None

        return self._build_absolute_avatar_url(avatar)


class ConversationMessageSerializer(serializers.ModelSerializer):
    id = serializers.CharField(read_only=True)
    conversation = serializers.CharField(source='conversation.id', read_only=True)
    sender = SimpleParticipantSerializer(read_only=True)

    class Meta:
        model = ConversationMessage
        fields = ['id', 'conversation', 'sender', 'message', 'message_type', 'attachment', 'is_seen', 'created_at']


class ConversationSerializer(serializers.ModelSerializer):
    id = serializers.CharField(read_only=True)
    created_by = serializers.CharField(source='created_by.id', read_only=True, allow_null=True)
    participants = serializers.SerializerMethodField()
    last_message = serializers.SerializerMethodField()
    unread_count = serializers.SerializerMethodField()

    class Meta:
        model = Conversation
        fields = [
            'id',
            'type',
            'created_by',
            'is_free_for_seeker',
            'free_toggled_at',
            'created_at',
            'participants',
            'last_message',
            'unread_count',
        ]

    def get_participants(self, obj):
        participants = obj.participants.select_related('user', 'user__profile', 'user__coach_profile').all()
        users = [p.user for p in participants]
        return SimpleParticipantSerializer(users, many=True).data

    def get_last_message(self, obj):
        msg = obj.messages.select_related('sender', 'sender__profile', 'sender__coach_profile').order_by('-created_at').first()
        if msg:
            return ConversationMessageSerializer(msg).data
        return None

    def get_unread_count(self, obj):
        request = self.context.get('request')
        if request and hasattr(request, 'user') and request.user.is_authenticated:
            user = request.user
            return obj.messages.exclude(sender=user).filter(is_seen=False).count()
        return 0


class SendMessageSerializer(serializers.Serializer):
    recipient_id = serializers.UUIDField(required=True)
    message = serializers.CharField(required=True, allow_blank=False)

    def validate_recipient_id(self, value):
        try:
            recipient = User.objects.get(id=value)
        except User.DoesNotExist:
            raise serializers.ValidationError("Recipient does not exist.")

        request = self.context.get('request')
        if request and request.user == recipient:
            raise serializers.ValidationError("You cannot send a message to yourself.")

        return value


class CallSerializer(serializers.ModelSerializer):
    id = serializers.CharField(read_only=True)
    conversation_id = serializers.CharField(source='conversation.id', read_only=True)
    caller = SimpleParticipantSerializer(read_only=True)
    receiver = SimpleParticipantSerializer(read_only=True)
    direction = serializers.SerializerMethodField()
    duration_seconds = serializers.IntegerField(read_only=True)

    class Meta:
        model = Call
        fields = [
            'id', 'conversation_id', 'caller', 'receiver',
            'direction', 'type', 'status', 'channel_name', 'started_at', 'ended_at',
            'duration_seconds', 'created_at'
        ]

    def get_direction(self, obj):
        request = self.context.get('request')
        if request and hasattr(request, 'user') and request.user.is_authenticated:
            if obj.caller_id == request.user.id:
                return 'outgoing'
            elif obj.receiver_id == request.user.id:
                return 'incoming'
        return None

