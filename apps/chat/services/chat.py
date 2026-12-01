from django.shortcuts import get_object_or_404
from django.db.models import Max
from django.core.exceptions import PermissionDenied
from django.contrib.auth import get_user_model
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from apps.chat.models import Conversation, ConversationParticipant, ConversationMessage

User = get_user_model()

def get_conversations_for_user(user):
    """
    Get all conversations for the given user, annotated with latest activity time
    and ordered by latest activity. Excludes conversations involving blocked users.
    """
    from apps.friends.services.friends import get_blocked_user_ids
    blocked_ids = get_blocked_user_ids(user)
    qs = Conversation.objects.filter(participants__user=user)
    if blocked_ids:
        qs = qs.exclude(participants__user_id__in=blocked_ids)

    return qs.annotate(
        last_activity=Max('messages__created_at')
    ).order_by('-last_activity', '-created_at')


def get_conversation_messages(user, conversation_id):
    """
    Get all messages for the given conversation if user is a participant and not blocked.
    """
    conversation = get_object_or_404(Conversation, id=conversation_id)
    if not ConversationParticipant.objects.filter(conversation=conversation, user=user).exists():
        raise PermissionDenied("You do not have access to this conversation.")

    from apps.friends.services.friends import get_blocked_user_ids
    blocked_ids = get_blocked_user_ids(user)
    if blocked_ids and conversation.participants.filter(user_id__in=blocked_ids).exists():
        raise PermissionDenied("You do not have access to this conversation.")

    return conversation.messages.select_related(
        'sender', 'sender__profile', 'sender__coach_profile'
    ).order_by('-created_at')


def get_direct_conversation_between(user1, user2):
    """
    Finds an existing DIRECT conversation between user1 and user2 without creating one.
    Returns None if no direct conversation exists.
    """
    if not user1 or not user2 or user1 == user2:
        return None

    conversations = Conversation.objects.filter(type='DIRECT', participants__user=user1)
    for conv in conversations:
        participants = list(ConversationParticipant.objects.filter(conversation=conv).values_list('user_id', flat=True))
        if len(participants) == 2 and user2.id in participants:
            return conv
    return None


def get_or_create_direct_conversation(user1, user2):
    """
    Get or create a DIRECT conversation between user1 and user2.
    Raises PermissionDenied if either user has blocked the other.
    """
    if user1 == user2:
        raise ValueError("You cannot create a conversation with yourself.")

    from apps.friends.services.friends import is_blocked_bidirectional
    if is_blocked_bidirectional(user1, user2):
        raise PermissionDenied("Cannot message a blocked user.")

    conversations = Conversation.objects.filter(type='DIRECT', participants__user=user1)
    conversation = None
    for conv in conversations:
        participants = list(ConversationParticipant.objects.filter(conversation=conv).values_list('user_id', flat=True))
        if len(participants) == 2 and user2.id in participants:
            conversation = conv
            break

    if not conversation:
        conversation = Conversation.objects.create(type='DIRECT', created_by=user1)
        ConversationParticipant.objects.create(conversation=conversation, user=user1)
        ConversationParticipant.objects.create(conversation=conversation, user=user2)

    return conversation


def broadcast_message(message_obj):
    """
    Broadcast a message object to all its conversation participants via WebSocket.
    """
    channel_layer = get_channel_layer()
    if channel_layer:
        # Avoid circular imports by importing inside function
        from apps.chat.serializers import ConversationMessageSerializer
        serialized_msg = ConversationMessageSerializer(message_obj).data
        participants = list(ConversationParticipant.objects.filter(
            conversation=message_obj.conversation
        ).values_list('user_id', flat=True))

        for participant_id in participants:
            async_to_sync(channel_layer.group_send)(
                f"user_group_{participant_id}",
                {
                    "type": "chat.message",
                    "data": serialized_msg
                }
            )


def create_message(sender, conversation, message_text):
    """
    Create a new message inside a conversation and broadcast it.
    Applies pay-per-text pre-authorization deduction if sending to a coach.
    Raises PermissionDenied if sender is blocked.
    """
    from django.db import transaction
    from apps.friends.services.friends import is_blocked_bidirectional

    if not ConversationParticipant.objects.filter(conversation=conversation, user=sender).exists():
        raise PermissionDenied("You are not a participant in this conversation.")

    recipient = None
    if conversation.type == 'DIRECT':
        other_participant = conversation.participants.exclude(user=sender).select_related('user').first()
        if other_participant:
            recipient = other_participant.user
            if is_blocked_bidirectional(sender, recipient):
                raise PermissionDenied("Cannot message a blocked user.")

            recipient_coach_profile = getattr(recipient, 'coach_profile', None)
            if recipient_coach_profile and recipient_coach_profile.status == 'inactive':
                from rest_framework.exceptions import ValidationError
                raise ValidationError({"detail": "Cannot send message to an inactive coach."})

    free_consumed = False
    with transaction.atomic():
        conv = Conversation.objects.select_for_update().get(id=conversation.id)
        if recipient:
            from apps.coaches.services.credit import charge_coach_cold_credit_if_needed
            charge_coach_cold_credit_if_needed(
                sender=sender,
                recipient=recipient,
                conversation=conv,
            )

        msg = ConversationMessage.objects.create(
            conversation=conv,
            sender=sender,
            message=message_text,
            message_type='TEXT'
        )

        if recipient:
            from apps.finance.services.pay_per_text import record_text_message_usage
            record_text_message_usage(
                sender=sender,
                recipient=recipient,
                message_obj=msg,
                conversation=conv,
            )

            # Free messaging is a single-message pass: once the seeker sends 1 free
            # message to a coach, revert the thread back to paid automatically.
            is_sender_coach = getattr(sender, 'role', '') == 'coach' or hasattr(sender, 'coach_profile')
            is_recipient_coach = hasattr(recipient, 'coach_profile')
            if not is_sender_coach and is_recipient_coach and conv.is_free_for_seeker:
                from django.utils import timezone
                conv.is_free_for_seeker = False
                conv.free_toggled_at = timezone.now()
                conv.save(update_fields=['is_free_for_seeker', 'free_toggled_at'])
                conversation.is_free_for_seeker = False
                conversation.free_toggled_at = conv.free_toggled_at
                free_consumed = True

    broadcast_message(msg)
    if free_consumed:
        broadcast_conversation_free_status(conv)
    return msg


def get_conversation_detail(user, conversation_id):
    """Retrieve a conversation if the user is a non-blocked participant."""
    conversation = get_object_or_404(Conversation, id=conversation_id)
    if not ConversationParticipant.objects.filter(conversation=conversation, user=user).exists():
        raise PermissionDenied("You do not have access to this conversation.")

    from apps.friends.services.friends import get_blocked_user_ids
    blocked_ids = get_blocked_user_ids(user)
    if blocked_ids and conversation.participants.filter(user_id__in=blocked_ids).exists():
        raise PermissionDenied("You do not have access to this conversation.")

    return conversation


def broadcast_conversation_free_status(conversation):
    """Broadcasts live conversation free-messaging toggle changes via WebSocket."""
    channel_layer = get_channel_layer()
    if not channel_layer:
        return
    participants = list(ConversationParticipant.objects.filter(
        conversation=conversation
    ).values_list('user_id', flat=True))
    payload = {
        "event": "conversation_free_toggled",
        "conversation_id": str(conversation.id),
        "is_free_for_seeker": bool(conversation.is_free_for_seeker),
    }
    for participant_id in participants:
        async_to_sync(channel_layer.group_send)(
            f"user_group_{participant_id}",
            {
                "type": "general.event",
                "data": payload,
            }
        )


def toggle_conversation_free_messaging(
    coach_user,
    *,
    conversation_id=None,
    recipient_id=None,
    is_free=None,
):
    """Allows a coach to activate or deactivate free seeker replies in a direct thread."""
    from django.utils import timezone

    if getattr(coach_user, 'role', '') != 'coach' and not hasattr(coach_user, 'coach_profile'):
        raise PermissionDenied("Only coaches can toggle free messaging.")

    if conversation_id:
        conversation = get_conversation_detail(coach_user, conversation_id)
    elif recipient_id:
        recipient = get_object_or_404(User, id=recipient_id)
        conversation = get_or_create_direct_conversation(coach_user, recipient)
    else:
        raise ValueError("Either conversation_id or recipient_id is required.")

    new_value = (not conversation.is_free_for_seeker) if is_free is None else bool(is_free)
    conversation.is_free_for_seeker = new_value
    conversation.free_toggled_at = timezone.now()
    conversation.save(update_fields=['is_free_for_seeker', 'free_toggled_at'])

    broadcast_conversation_free_status(conversation)
    return conversation


def send_message_by_recipient_id(sender, recipient_id, message_text):
    """
    Send a message to a recipient user. Creates/reuses conversation and broadcasts message.
    """
    recipient = get_object_or_404(User, id=recipient_id)
    conversation = get_or_create_direct_conversation(sender, recipient)
    return create_message(sender, conversation, message_text)


def mark_conversation_as_seen(user, conversation_id):
    """
    Mark all incoming messages in the conversation as seen.
    """
    conversation = get_object_or_404(Conversation, id=conversation_id)
    if not ConversationParticipant.objects.filter(conversation=conversation, user=user).exists():
        raise PermissionDenied("You do not have access to this conversation.")

    updated_count = conversation.messages.exclude(sender=user).filter(is_seen=False).update(is_seen=True)
    return updated_count
