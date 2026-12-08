import uuid
from decimal import Decimal
from typing import Optional, Dict, Any
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import models
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer

from apps.chat.models import Call, Conversation, ConversationParticipant
from apps.chat.services.chat import get_or_create_direct_conversation
from common.agora.generator import generate_agora_rtc_token
from common.agora.rtc_token_builder import Role_Publisher

User = get_user_model()


def calculate_agora_uid(user) -> int:
    """
    Generate a stable, positive 31-bit integer Agora UID derived from the user's UUID.
    """
    if hasattr(user, 'id') and isinstance(user.id, uuid.UUID):
        return int((user.id.int & 0x7FFFFFFF) % 1000000000) + 1
    elif hasattr(user, 'id') and isinstance(user.id, int):
        return user.id
    return 1


def serialize_participant(user) -> Dict[str, Any]:
    """
    Serialize essential participant data for call WebSocket signaling and REST responses.
    """
    if not user:
        return {}

    full_name = None
    avatar = None

    if getattr(user, 'role', '') == 'coach':
        coach_profile = getattr(user, 'coach_profile', None)
        if coach_profile:
            full_name = getattr(coach_profile, 'name', None)
            avatar = coach_profile.avatar.url if getattr(coach_profile, 'avatar', None) else None
    else:
        profile = getattr(user, 'profile', None)
        if profile:
            full_name = getattr(profile, 'full_name', None)
            avatar = profile.avatar.url if getattr(profile, 'avatar', None) else None

    if not full_name:
        full_name = getattr(user, 'full_name', '') or getattr(user, 'username', '') or getattr(user, 'email', '')

    return {
        "id": str(user.id),
        "email": getattr(user, 'email', ''),
        "role": getattr(user, 'role', 'user'),
        "full_name": full_name,
        "avatar": avatar,
    }


def send_user_ws_event(user_id: Any, event_name: str, payload: Dict[str, Any]) -> None:
    """
    Send a real-time event to the specified user's personal WebSocket group channel.
    """
    channel_layer = get_channel_layer()
    if channel_layer:
        async_to_sync(channel_layer.group_send)(
            f"user_group_{user_id}",
            {
                "type": "call.event",
                "data": {
                    "event": event_name,
                    "data": payload
                }
            }
        )


def initiate_call(
    caller,
    receiver_id: Any,
    call_type: str = Call.CallType.AUDIO,
    conversation_id: Optional[Any] = None
) -> Call:
    """
    Initiates a 1-on-1 audio or video call from caller to receiver.
    Sends `call:incoming` event to receiver and `call:initiated` to caller.
    """
    try:
        receiver = User.objects.get(id=receiver_id)
    except (User.DoesNotExist, ValueError):
        raise ValidationError({"receiver_id": "Receiver user does not exist."})

    if caller.id == receiver.id:
        raise ValidationError({"receiver_id": "You cannot call yourself."})

    from apps.friends.services.friends import is_blocked_bidirectional
    if is_blocked_bidirectional(caller, receiver):
        raise ValidationError({"receiver_id": "Cannot call this user."})

    receiver_coach_profile = getattr(receiver, 'coach_profile', None)
    if receiver_coach_profile and receiver_coach_profile.status == 'inactive':
        raise ValidationError({"detail": "Cannot call an inactive coach."})

    # Validate or fetch conversation
    if conversation_id:
        conversation = get_object_or_404(Conversation, id=conversation_id)
    else:
        conversation = get_or_create_direct_conversation(caller, receiver)

    # Normalize call type
    call_type_upper = (call_type or Call.CallType.AUDIO).upper()
    if call_type_upper not in Call.CallType.values:
        call_type_upper = Call.CallType.AUDIO

    # Check if receiver is currently in an active call (accepted or ringing)
    active_receiver_call = Call.objects.filter(
        models.Q(caller=receiver) | models.Q(receiver=receiver),
        status__in=[Call.CallStatus.RINGING, Call.CallStatus.ACCEPTED]
    ).first()

    if active_receiver_call:
        # Send busy event to caller
        busy_data = {
            "receiver_id": str(receiver.id),
            "message": "User is currently busy in another call."
        }
        send_user_ws_event(caller.id, "call:busy", busy_data)
        raise ValidationError({"detail": "User is currently busy in another call."})

    now = timezone.now()

    # Pay-per-call pre-authorization check if calling a coach without an active booking session
    coach_profile = getattr(receiver, 'coach_profile', None)
    call_auth = None
    if coach_profile:
        from apps.coaches.models import BookingSession
        has_active_booking = BookingSession.objects.filter(
            coach=coach_profile,
            user=caller,
            status='CONFIRMED',
            schedule__start_time__lte=now,
            schedule__end_time__gte=now
        ).exists()

        if not has_active_booking:
            if not getattr(coach_profile, 'is_per_minute_active', True):
                raise ValidationError({
                    "detail": "This coach has currently turned off pay-per-minute calls.",
                    "code": "pay_per_minute_disabled",
                })

            if getattr(coach_profile, 'per_minute_rate', Decimal('0.00')) > Decimal('0.00'):
                from apps.finance.models import CallAuthorization
                from apps.finance.services.pay_per_call import create_call_pre_authorization

                # Look for an unassigned valid authorization created for this coach
                call_auth = CallAuthorization.objects.filter(
                    user=caller,
                    coach=coach_profile,
                    call__isnull=True,
                    status__in=[CallAuthorization.AuthStatus.AUTHORIZED, CallAuthorization.AuthStatus.REAUTHORIZED]
                ).order_by('-created_at').first()

                if not call_auth:
                    payment_profile = getattr(caller, 'payment_profile', None)
                    if payment_profile and payment_profile.default_payment_method_id:
                        call_auth = create_call_pre_authorization(caller, coach_profile.id, duration_minutes=15)
                    else:
                        required_amount = (Decimal(15) * coach_profile.per_minute_rate).quantize(Decimal('0.01'))
                        raise ValidationError({
                            "detail": f"Pre-authorization of ${required_amount:.2f} (15 minutes) is required before calling this coach.",
                            "code": "pre_authorization_required",
                            "coach_id": str(coach_profile.id),
                            "per_minute_rate": str(coach_profile.per_minute_rate),
                            "required_amount": str(required_amount)
                        })

    call_id = uuid.uuid4()
    channel_name = f"call_{call_id.hex}"

    call = Call.objects.create(
        id=call_id,
        conversation=conversation,
        caller=caller,
        receiver=receiver,
        type=call_type_upper,
        status=Call.CallStatus.RINGING,
        channel_name=channel_name,
        started_at=now
    )

    if call_auth:
        call_auth.call = call
        call_auth.save(update_fields=['call'])

    caller_data = serialize_participant(caller)
    receiver_data = serialize_participant(receiver)

    incoming_payload = {
        "call_id": str(call.id),
        "conversation_id": str(call.conversation.id),
        "type": call.type,
        "caller": caller_data,
        "receiver": receiver_data,
        "started_at": now.isoformat(),
        "status": call.status
    }

    # Dispatch to receiver
    send_user_ws_event(receiver.id, "call:incoming", incoming_payload)

    # Dispatch confirmation to caller
    initiated_payload = {
        "call_id": str(call.id),
        "conversation_id": str(call.conversation.id),
        "type": call.type,
        "caller": caller_data,
        "receiver": receiver_data,
        "started_at": now.isoformat(),
        "status": call.status
    }
    send_user_ws_event(caller.id, "call:initiated", initiated_payload)

    return call


def accept_call(user, call_id: Any) -> Call:
    """
    Accept an incoming call by the receiver.
    Generates Agora RTC tokens for both parties and broadcasts `call:accepted`.
    """
    call = get_object_or_404(
        Call.objects.select_related(
            'caller', 'receiver', 'conversation',
            'caller__profile', 'caller__coach_profile',
            'receiver__profile', 'receiver__coach_profile'
        ),
        id=call_id
    )

    if call.receiver_id != user.id:
        raise PermissionDenied("Only the designated call receiver can accept this call.")

    if call.status != Call.CallStatus.RINGING:
        raise ValidationError({"detail": f"Call cannot be accepted in current state '{call.status}'."})

    call.status = Call.CallStatus.ACCEPTED
    if not call.channel_name:
        call.channel_name = f"call_{call.id.hex}"
    call.save(update_fields=['status', 'channel_name'])

    # Agora token generation
    caller_uid = calculate_agora_uid(call.caller)
    receiver_uid = calculate_agora_uid(call.receiver)
    if caller_uid == receiver_uid:
        receiver_uid = caller_uid + 1

    expire_seconds = 7200  # 2 hours validity
    caller_token = generate_agora_rtc_token(
        channel_name=call.channel_name,
        uid=caller_uid,
        expire_seconds=expire_seconds,
        role=Role_Publisher
    )
    receiver_token = generate_agora_rtc_token(
        channel_name=call.channel_name,
        uid=receiver_uid,
        expire_seconds=expire_seconds,
        role=Role_Publisher
    )

    app_id = getattr(settings, 'AGORA_APP_ID', '')
    now_iso = timezone.now().isoformat()
    caller_data = serialize_participant(call.caller)
    receiver_data = serialize_participant(call.receiver)

    # Broadcast to caller
    caller_payload = {
        "call_id": str(call.id),
        "conversation_id": str(call.conversation_id),
        "channel_name": call.channel_name,
        "agora_app_id": app_id,
        "token": caller_token,
        "uid": caller_uid,
        "role": "publisher",
        "type": call.type,
        "status": call.status,
        "caller": caller_data,
        "receiver": receiver_data,
        "accepted_at": now_iso
    }
    send_user_ws_event(call.caller_id, "call:accepted", caller_payload)

    # Broadcast to receiver
    receiver_payload = {
        "call_id": str(call.id),
        "conversation_id": str(call.conversation_id),
        "channel_name": call.channel_name,
        "agora_app_id": app_id,
        "token": receiver_token,
        "uid": receiver_uid,
        "role": "publisher",
        "type": call.type,
        "status": call.status,
        "caller": caller_data,
        "receiver": receiver_data,
        "accepted_at": now_iso
    }
    send_user_ws_event(call.receiver_id, "call:accepted", receiver_payload)

    return call


def reject_call(user, call_id: Any, reason: str = "declined") -> Call:
    """
    Reject/decline an incoming call by the receiver.
    Broadcasts `call:rejected` to caller and receiver.
    """
    call = get_object_or_404(Call, id=call_id)

    if call.receiver_id != user.id:
        raise PermissionDenied("Only the designated call receiver can decline this call.")

    if call.status != Call.CallStatus.RINGING:
        raise ValidationError({"detail": f"Call cannot be declined in current state '{call.status}'."})

    call.status = Call.CallStatus.DECLINED
    call.ended_at = timezone.now()
    call.compute_duration()
    call.save(update_fields=['status', 'ended_at', 'duration_seconds'])

    # Release any pre-authorization hold
    try:
        from apps.finance.services.pay_per_call import release_call_authorization
        call_auth = getattr(call, 'authorization', None)
        if call_auth:
            release_call_authorization(call_auth)
    except Exception:
        pass

    payload = {
        "call_id": str(call.id),
        "reason": reason,
        "status": call.status,
        "ended_at": call.ended_at.isoformat()
    }
    send_user_ws_event(call.caller_id, "call:rejected", payload)
    send_user_ws_event(call.receiver_id, "call:rejected", payload)

    return call


def cancel_call(user, call_id: Any) -> Call:
    """
    Cancel an outgoing call by the caller before it is accepted.
    Broadcasts `call:cancelled` to receiver and caller.
    """
    call = get_object_or_404(Call, id=call_id)

    if call.caller_id != user.id:
        raise PermissionDenied("Only the call initiator can cancel this call.")

    if call.status != Call.CallStatus.RINGING:
        raise ValidationError({"detail": f"Call cannot be cancelled in current state '{call.status}'."})

    call.status = Call.CallStatus.CANCELLED
    call.ended_at = timezone.now()
    call.compute_duration()
    call.save(update_fields=['status', 'ended_at', 'duration_seconds'])

    # Release any pre-authorization hold
    try:
        from apps.finance.services.pay_per_call import release_call_authorization
        call_auth = getattr(call, 'authorization', None)
        if call_auth:
            release_call_authorization(call_auth)
    except Exception:
        pass

    payload = {
        "call_id": str(call.id),
        "reason": "cancelled_by_caller",
        "status": call.status,
        "ended_at": call.ended_at.isoformat()
    }
    send_user_ws_event(call.receiver_id, "call:cancelled", payload)
    send_user_ws_event(call.caller_id, "call:cancelled", payload)

    return call


def mark_call_missed(user, call_id: Any) -> Call:
    """
    Mark a ringing call as missed when receiver does not answer.
    Broadcasts `call:missed` to receiver and caller.
    """
    call = get_object_or_404(Call, id=call_id)

    if user.id not in [call.caller_id, call.receiver_id]:
        raise PermissionDenied("You are not a participant in this call.")

    if call.status != Call.CallStatus.RINGING:
        raise ValidationError({"detail": f"Call cannot be marked as missed in current state '{call.status}'."})

    call.status = Call.CallStatus.MISSED
    call.ended_at = timezone.now()
    call.compute_duration()
    call.save(update_fields=['status', 'ended_at', 'duration_seconds'])

    # Release any pre-authorization hold
    try:
        from apps.finance.services.pay_per_call import release_call_authorization
        call_auth = getattr(call, 'authorization', None)
        if call_auth:
            release_call_authorization(call_auth)
    except Exception:
        pass

    payload = {
        "call_id": str(call.id),
        "reason": "call_missed",
        "status": call.status,
        "ended_at": call.ended_at.isoformat()
    }
    send_user_ws_event(call.receiver_id, "call:missed", payload)
    send_user_ws_event(call.caller_id, "call:missed", payload)

    return call


def end_call(user, call_id: Any) -> Call:
    """
    End an active or ringing call by either participant.
    Broadcasts `call:ended` to both participants and settles pay-per-call.
    """
    call = get_object_or_404(Call, id=call_id)

    if user.id not in [call.caller_id, call.receiver_id]:
        raise PermissionDenied("You are not a participant in this call.")

    if call.status not in [Call.CallStatus.ACCEPTED, Call.CallStatus.RINGING]:
        raise ValidationError({"detail": f"Call is not currently active (status: '{call.status}')."})

    call.status = Call.CallStatus.COMPLETED
    call.ended_at = timezone.now()
    call.compute_duration()
    call.save(update_fields=['status', 'ended_at', 'duration_seconds'])

    # Settle pay-per-call pre-authorization if applicable
    captured_amount = None
    try:
        from apps.finance.services.pay_per_call import settle_call_authorization
        call_auth = settle_call_authorization(call)
        if call_auth and call_auth.captured_amount:
            captured_amount = str(call_auth.captured_amount)
    except Exception:
        pass

    payload = {
        "call_id": str(call.id),
        "ended_by": str(user.id),
        "status": call.status,
        "started_at": call.started_at.isoformat() if call.started_at else None,
        "ended_at": call.ended_at.isoformat(),
        "duration_seconds": call.duration_seconds,
        "captured_amount": captured_amount
    }
    send_user_ws_event(call.caller_id, "call:ended", payload)
    send_user_ws_event(call.receiver_id, "call:ended", payload)

    return call


def check_and_reauthorize_active_call(call_id: Any) -> Dict[str, Any]:
    """
    Checks active call duration. If approaching authorized limit (e.g. 14 minutes),
    attempts to re-authorize another 15 minutes behind the scenes.
    If duration exceeded without successful re-auth, automatically terminates the call.
    """
    call = get_object_or_404(Call, id=call_id)
    if call.status != Call.CallStatus.ACCEPTED:
        return {"status": call.status, "message": "Call is not currently in progress."}

    call_auth = getattr(call, 'authorization', None)
    if not call_auth:
        return {"status": call.status, "message": "No pay-per-call authorization on this call."}

    from apps.finance.models import CallAuthorization
    from apps.finance.services.pay_per_call import reauthorize_call_for_extension

    duration = call.compute_duration()
    limit = call_auth.duration_authorized_seconds
    reauth_threshold = max(60, limit - 60)  # 14 minutes into a 15-minute authorization

    if duration >= limit:
        # Limit reached -> automatically close call
        end_call(user=call.caller, call_id=call.id)
        limit_data = {
            "call_id": str(call.id),
            "reason": "authorized_duration_limit_reached",
            "duration_seconds": duration
        }
        send_user_ws_event(call.caller_id, "call:limit_ended", limit_data)
        send_user_ws_event(call.receiver_id, "call:limit_ended", limit_data)
        return {"status": "ended", "reason": "duration_limit_reached", "duration_seconds": duration}

    if duration >= reauth_threshold and call_auth.status == CallAuthorization.AuthStatus.AUTHORIZED:
        success, error = reauthorize_call_for_extension(call_auth, extension_minutes=15)
        if success:
            ext_payload = {
                "call_id": str(call.id),
                "new_duration_limit": call_auth.duration_authorized_seconds,
                "extended_by_seconds": 900
            }
            send_user_ws_event(call.caller_id, "call:extended", ext_payload)
            send_user_ws_event(call.receiver_id, "call:extended", ext_payload)
            return {"status": "extended", "new_limit": call_auth.duration_authorized_seconds}
        else:
            remaining = max(0, limit - duration)
            warn_payload = {
                "call_id": str(call.id),
                "remaining_seconds": remaining,
                "message": f"Background re-authorization failed: {error}. Call will end in {remaining} seconds."
            }
            send_user_ws_event(call.caller_id, "call:reauth_warning", warn_payload)
            send_user_ws_event(call.receiver_id, "call:reauth_warning", warn_payload)
            return {"status": "reauth_failed", "error": error, "remaining_seconds": remaining}

    return {"status": "active", "duration_seconds": duration, "duration_limit": limit}


def get_call_history(
    user,
    role: Optional[str] = None,
    direction: Optional[str] = None,
    status: Optional[str] = None,
    call_type: Optional[str] = None,
    search: Optional[str] = None,
    date_from: Optional[Any] = None,
    date_to: Optional[Any] = None,
    ordering: Optional[str] = None,
):
    """
    Retrieve call history for the given user with optional filtering, search, and ordering.
    """
    queryset = Call.objects.filter(
        models.Q(caller=user) | models.Q(receiver=user)
    )

    # 1. Role filter (counterpart's role: coach or user)
    if role:
        role_clean = role.strip().lower()
        if role_clean in ['coach', 'user', 'admin']:
            queryset = queryset.filter(
                models.Q(caller=user, receiver__role=role_clean) |
                models.Q(receiver=user, caller__role=role_clean)
            )

    # 2. Direction filter (incoming, outgoing, missed)
    if direction:
        direction_clean = direction.strip().lower()
        if direction_clean == 'incoming':
            queryset = queryset.filter(receiver=user)
        elif direction_clean == 'outgoing':
            queryset = queryset.filter(caller=user)
        elif direction_clean == 'missed':
            # Missed call is when the user missed the incoming call (not answered)
            queryset = queryset.filter(receiver=user, status=Call.CallStatus.MISSED)

    # 3. Status filter (case-insensitive exact match)
    if status:
        status_clean = status.strip().upper()
        if status_clean in Call.CallStatus.values:
            queryset = queryset.filter(status=status_clean)

    # 4. Call type filter (AUDIO, VIDEO)
    if call_type:
        type_clean = call_type.strip().upper()
        if type_clean in Call.CallType.values:
            queryset = queryset.filter(type=type_clean)

    # 5. Search query (searches counterpart's name, email, or username)
    if search and search.strip():
        term = search.strip()
        queryset = queryset.filter(
            (models.Q(caller=user) & (
                models.Q(receiver__email__icontains=term) |
                models.Q(receiver__username__icontains=term) |
                models.Q(receiver__profile__full_name__icontains=term) |
                models.Q(receiver__coach_profile__name__icontains=term)
            )) |
            (models.Q(receiver=user) & (
                models.Q(caller__email__icontains=term) |
                models.Q(caller__username__icontains=term) |
                models.Q(caller__profile__full_name__icontains=term) |
                models.Q(caller__coach_profile__name__icontains=term)
            ))
        )

    # 6. Date range filtering (by started_at or created_at)
    if date_from:
        queryset = queryset.filter(
            models.Q(started_at__date__gte=date_from) |
            models.Q(started_at__isnull=True, created_at__date__gte=date_from)
        )
    if date_to:
        queryset = queryset.filter(
            models.Q(started_at__date__lte=date_to) |
            models.Q(started_at__isnull=True, created_at__date__lte=date_to)
        )

    # 7. Ordering
    order_map = {
        '-started_at': ['-started_at', '-created_at'],
        'started_at': ['started_at', 'created_at'],
        '-created_at': ['-created_at'],
        'created_at': ['created_at'],
        '-duration': ['-duration_seconds', '-started_at'],
        'duration': ['duration_seconds', 'started_at'],
    }
    if ordering and ordering in order_map:
        order_fields = order_map[ordering]
    else:
        order_fields = ['-started_at', '-created_at']

    return queryset.select_related(
        'caller', 'receiver', 'conversation',
        'caller__profile', 'caller__coach_profile',
        'receiver__profile', 'receiver__coach_profile'
    ).order_by(*order_fields)
