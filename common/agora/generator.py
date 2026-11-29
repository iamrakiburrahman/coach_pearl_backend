import logging
import uuid
from django.conf import settings
from common.agora.rtc_token_builder import RtcTokenBuilder, Role_Publisher, Role_Subscriber

logger = logging.getLogger(__name__)


def is_valid_hex_id(value: str) -> bool:
    """Check if string is a valid 32-character hexadecimal Agora ID/Certificate."""
    if not isinstance(value, str) or len(value) != 32:
        return False
    try:
        bytes.fromhex(value)
        return True
    except (ValueError, TypeError):
        return False


def generate_agora_rtc_token(
    channel_name: str,
    uid: int,
    expire_seconds: int,
    role: int = Role_Publisher
) -> str:
    """
    Generate an Agora RTC token for the given channel name, user ID, role, and expiration.
    
    :param channel_name: Unique channel/room identifier (e.g. session_<booking_id>).
    :param uid: Numeric user ID (1 to 2^32-1).
    :param expire_seconds: Token validity duration in seconds (from now until session end).
    :param role: Role_Publisher (1) for interactive audio/video, Role_Subscriber (2) for view only.
    :return: Agora RTC Token string.
    """
    app_id = getattr(settings, 'AGORA_APP_ID', '') or ''
    app_cert = getattr(settings, 'AGORA_APP_CERTIFICATE', '') or ''

    # Ensure expire_seconds is positive
    expire_seconds = max(60, int(expire_seconds))

    # If real 32-character hex credentials are provided, generate standard Agora token
    if is_valid_hex_id(app_id) and is_valid_hex_id(app_cert):
        try:
            token = RtcTokenBuilder.build_token_with_uid(
                app_id=app_id,
                app_certificate=app_cert,
                channel_name=channel_name,
                uid=uid,
                role=role,
                token_expire=expire_seconds,
                privilege_expire=expire_seconds
            )
            return token
        except Exception as e:
            logger.warning("Failed to build Agora token with credentials: %s", str(e))

    # Mock / fallback token for testing and development environments
    mock_token = f"007mock_{uuid.uuid4().hex}_{channel_name}_{uid}_{expire_seconds}"
    return mock_token
