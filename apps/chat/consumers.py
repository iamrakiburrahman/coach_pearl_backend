import json
import logging
from typing import Any, Dict
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from channels.db import database_sync_to_async
from django.contrib.auth import get_user_model
from rest_framework.exceptions import APIException
from django.core.cache import cache

from .models import Conversation
from .services.chat import create_message, send_message_by_recipient_id
from .services.call import (
    initiate_call,
    accept_call,
    reject_call,
    cancel_call,
    mark_call_missed,
    end_call
)
from .services.presence import (
    mark_user_online,
    mark_user_offline,
    refresh_user_heartbeat
)

logger = logging.getLogger(__name__)
User = get_user_model()


@database_sync_to_async
def save_message_by_conversation(sender, conversation_id, message_text):
    try:
        conversation = Conversation.objects.get(id=conversation_id)
        create_message(sender, conversation, message_text)
        return None
    except Exception as e:
        return _ws_error_message(e)


@database_sync_to_async
def save_message_by_recipient(sender, recipient_id, message_text):
    try:
        send_message_by_recipient_id(sender, recipient_id, message_text)
        return None
    except Exception as e:
        return _ws_error_message(e)


def _ws_error_message(exc) -> str:
    """Flatten DRF ValidationError.detail into a readable string for clients."""
    detail = getattr(exc, 'detail', None)
    if isinstance(detail, dict):
        if 'detail' in detail:
            return str(detail['detail'])
        parts = []
        for key, value in detail.items():
            if key in ('code', 'coach_id', 'per_minute_rate', 'required_amount'):
                continue
            parts.append(str(value))
        if parts:
            return '; '.join(parts)
    if detail is not None:
        return str(detail)
    return str(exc)


@database_sync_to_async
def async_initiate_call(caller, receiver_id, call_type='AUDIO', conversation_id=None):
    try:
        call = initiate_call(caller, receiver_id, call_type, conversation_id)
        return None, str(call.id)
    except Exception as e:
        return _ws_error_message(e), None


@database_sync_to_async
def async_accept_call(user, call_id):
    try:
        call = accept_call(user, call_id)
        return None, str(call.id)
    except Exception as e:
        return _ws_error_message(e), None


@database_sync_to_async
def async_reject_call(user, call_id, reason="declined"):
    try:
        call = reject_call(user, call_id, reason)
        return None, str(call.id)
    except Exception as e:
        return _ws_error_message(e), None


@database_sync_to_async
def async_cancel_call(user, call_id):
    try:
        call = cancel_call(user, call_id)
        return None, str(call.id)
    except Exception as e:
        return _ws_error_message(e), None


@database_sync_to_async
def async_miss_call(user, call_id):
    try:
        call = mark_call_missed(user, call_id)
        return None, str(call.id)
    except Exception as e:
        return _ws_error_message(e), None


@database_sync_to_async
def async_end_call(user, call_id):
    try:
        call = end_call(user, call_id)
        return None, str(call.id)
    except Exception as e:
        return _ws_error_message(e), None


@database_sync_to_async
def async_check_and_reauthorize_call(call_id):
    try:
        from .services.call import check_and_reauthorize_active_call
        return None, check_and_reauthorize_active_call(call_id)
    except Exception as e:
        return _ws_error_message(e), None


class RealtimeConsumer(AsyncJsonWebsocketConsumer):
    """
    Extensible WebSocket consumer handling real-time communication:
    - Audio & Video Call Signaling with Agora RTC session dispatch
    - Direct and group chat messaging
    - Generic notifications and event broadcasting
    """

    async def connect(self):
        self.user = self.scope.get("user")
        if not self.user or self.user.is_anonymous:
            await self.close(code=4001)
            return

        self.group_name = f"user_group_{self.user.id}"
        await self.channel_layer.group_add(
            self.group_name,
            self.channel_name
        )
        await self.accept()

        await self.mark_online()

        # Send initial connection confirmation
        await self.send_json({
            "event": "connected",
            "data": {
                "user_id": str(self.user.id),
                "status": "online"
            }
        })

    async def disconnect(self, close_code):
        if hasattr(self, 'group_name'):
            await self.channel_layer.group_discard(
                self.group_name,
                self.channel_name
            )
        await self.mark_offline()

    async def receive_json(self, content: Dict[str, Any], **kwargs):
        # Support both 'action'/'command' and 'event' keys
        action = content.get("action") or content.get("event") or content.get("command")
        if not action:
            await self.send_json({
                "event": "error",
                "error": "Missing 'action', 'event', or 'command' field.",
                "data": {"error": "Missing 'action', 'event', or 'command' field."}
            })
            return

        payload = content.get("data") if isinstance(content.get("data"), dict) else content

        # Route action to appropriate handler
        if action in ["heartbeat"]:
            await self.handle_heartbeat(payload)
        elif action in ["send_message", "chat:send_message", "chat_message"]:
            await self.handle_chat_message(payload)
        elif action in ["call:start", "call_start", "call:initiate", "call_initiate"]:
            await self.handle_call_start(payload)
        elif action in ["call:accept", "call_accept"]:
            await self.handle_call_accept(payload)
        elif action in ["call:reject", "call_reject", "call:decline", "call_decline"]:
            await self.handle_call_reject(payload)
        elif action in ["call:cancel", "call_cancel"]:
            await self.handle_call_cancel(payload)
        elif action in ["call:missed", "call_missed", "call:timeout", "call_timeout"]:
            await self.handle_call_missed(payload)
        elif action in ["call:end", "call_end"]:
            await self.handle_call_end(payload)
        elif action in ["call:heartbeat", "call:check_duration", "call_check"]:
            await self.handle_call_check_duration(payload)
        elif action == "ping":
            await self.send_json({"event": "pong", "data": {"status": "ok"}})
        else:
            await self.send_json({
                "event": "error",
                "error": f"Unknown command '{action}'.",
                "data": {"error": f"Unknown command '{action}'."}
            })

    async def handle_heartbeat(self, payload: Dict[str, Any]):
        if hasattr(self, 'user') and self.user and self.user.is_authenticated:
            await refresh_user_heartbeat(self.user.id)
        await self.send_json({
            "event": "heartbeat_ack",
            "data": {"status": "ok"}
        })

    async def handle_chat_message(self, payload: Dict[str, Any]):
        message_text = payload.get("message")
        if not message_text:
            await self.send_json({
                "event": "error",
                "error": "Missing 'message' field.",
                "data": {"error": "Missing 'message' field."}
            })
            return

        recipient_id = payload.get("recipient_id")
        conversation_id = payload.get("conversation_id")

        if not recipient_id and not conversation_id:
            await self.send_json({
                "event": "error",
                "error": "Either 'recipient_id' or 'conversation_id' must be provided.",
                "data": {"error": "Either 'recipient_id' or 'conversation_id' must be provided."}
            })
            return

        if conversation_id:
            error = await save_message_by_conversation(self.user, conversation_id, message_text)
        else:
            error = await save_message_by_recipient(self.user, recipient_id, message_text)

        if error:
            await self.send_json({
                "event": "error",
                "error": error,
                "data": {"error": error}
            })

    async def handle_call_start(self, payload: Dict[str, Any]):
        receiver_id = payload.get("receiver_id") or payload.get("recipient_id")
        if not receiver_id:
            await self.send_json({
                "event": "error",
                "error": "Missing 'receiver_id' for call initiation.",
                "data": {"error": "Missing 'receiver_id' for call initiation."}
            })
            return

        call_type = payload.get("type", "AUDIO")
        conversation_id = payload.get("conversation_id")

        error, call_id = await async_initiate_call(
            self.user,
            receiver_id=receiver_id,
            call_type=call_type,
            conversation_id=conversation_id
        )

        if error:
            await self.send_json({
                "event": "call:error",
                "error": error,
                "data": {"error": error, "action": "call:start"}
            })

    async def handle_call_accept(self, payload: Dict[str, Any]):
        call_id = payload.get("call_id")
        if not call_id:
            await self.send_json({
                "event": "error",
                "error": "Missing 'call_id' for call accept.",
                "data": {"error": "Missing 'call_id' for call accept."}
            })
            return

        error, _ = await async_accept_call(self.user, call_id=call_id)
        if error:
            await self.send_json({
                "event": "call:error",
                "error": error,
                "data": {"error": error, "action": "call:accept"}
            })

    async def handle_call_reject(self, payload: Dict[str, Any]):
        call_id = payload.get("call_id")
        if not call_id:
            await self.send_json({
                "event": "error",
                "error": "Missing 'call_id' for call reject.",
                "data": {"error": "Missing 'call_id' for call reject."}
            })
            return

        reason = payload.get("reason", "declined")
        error, _ = await async_reject_call(self.user, call_id=call_id, reason=reason)
        if error:
            await self.send_json({
                "event": "call:error",
                "error": error,
                "data": {"error": error, "action": "call:reject"}
            })

    async def handle_call_cancel(self, payload: Dict[str, Any]):
        call_id = payload.get("call_id")
        if not call_id:
            await self.send_json({
                "event": "error",
                "error": "Missing 'call_id' for call cancel.",
                "data": {"error": "Missing 'call_id' for call cancel."}
            })
            return

        error, _ = await async_cancel_call(self.user, call_id=call_id)
        if error:
            await self.send_json({
                "event": "call:error",
                "error": error,
                "data": {"error": error, "action": "call:cancel"}
            })

    async def handle_call_missed(self, payload: Dict[str, Any]):
        call_id = payload.get("call_id")
        if not call_id:
            await self.send_json({
                "event": "error",
                "error": "Missing 'call_id' for call missed.",
                "data": {"error": "Missing 'call_id' for call missed."}
            })
            return

        error, _ = await async_miss_call(self.user, call_id=call_id)
        if error:
            await self.send_json({
                "event": "call:error",
                "error": error,
                "data": {"error": error, "action": "call:missed"}
            })

    async def handle_call_end(self, payload: Dict[str, Any]):
        call_id = payload.get("call_id")
        if not call_id:
            await self.send_json({
                "event": "error",
                "error": "Missing 'call_id' for call end.",
                "data": {"error": "Missing 'call_id' for call end."}
            })
            return

        error, _ = await async_end_call(self.user, call_id=call_id)
        if error:
            await self.send_json({
                "event": "call:error",
                "error": error,
                "data": {"error": error, "action": "call:end"}
            })

    async def handle_call_check_duration(self, payload: Dict[str, Any]):
        call_id = payload.get("call_id")
        if not call_id:
            await self.send_json({
                "event": "error",
                "error": "Missing 'call_id' for call check.",
                "data": {"error": "Missing 'call_id' for call check."}
            })
            return

        error, result = await async_check_and_reauthorize_call(call_id=call_id)
        if error:
            await self.send_json({
                "event": "call:error",
                "error": error,
                "data": {"error": error, "action": "call:check_duration"}
            })
        else:
            await self.send_json({
                "event": "call:check_result",
                "data": result
            })

    # Channel Layer Event Handlers
    async def chat_message(self, event: Dict[str, Any]):
        """Send chat message event to WebSocket client."""
        await self.send_json(event["data"])

    async def call_event(self, event: Dict[str, Any]):
        """Send call event to WebSocket client."""
        await self.send_json(event["data"])

    async def general_event(self, event: Dict[str, Any]):
        """Send general/notification event to WebSocket client."""
        await self.send_json(event["data"])

    # online status
    async def mark_online(self):
        if hasattr(self, 'user') and self.user and self.user.is_authenticated:
            return await mark_user_online(self.user.id, self.channel_name)
        return False
    
    async def mark_offline(self):
        if hasattr(self, 'user') and self.user and self.user.is_authenticated:
            return await mark_user_offline(self.user.id, self.channel_name)
        return False

# Alias for backward compatibility
ChatConsumer = RealtimeConsumer
