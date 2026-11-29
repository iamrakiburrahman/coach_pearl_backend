from typing import Any, Dict, Optional
from django.contrib.auth import get_user_model
from apps.ai.models import AITriggerLog

User = get_user_model()


def log_ai_trigger(
    trigger_type: str,
    is_success: bool = True,
    response_time_seconds: float = 0.0,
    user: Optional[Any] = None,
    metadata: Optional[Dict[str, Any]] = None
) -> AITriggerLog:
    """
    Record an AI trigger execution into AITriggerLog.
    """
    user_instance = user if user and getattr(user, 'is_authenticated', False) else None
    return AITriggerLog.objects.create(
        user=user_instance,
        trigger_type=trigger_type,
        is_success=is_success,
        response_time_seconds=max(0.0, float(response_time_seconds)),
        metadata=metadata or {}
    )
