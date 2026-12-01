from typing import Any, Dict, Optional
import requests
from django.conf import settings
from django.contrib.auth import get_user_model
from rest_framework import serializers
from rest_framework_simplejwt.tokens import RefreshToken

User = get_user_model()

GOOGLE_TOKENINFO_URL = "https://oauth2.googleapis.com/tokeninfo"
GOOGLE_USERINFO_URL = "https://www.googleapis.com/oauth2/v3/userinfo"


def _allowed_google_client_ids() -> set[str]:
    """Collect any configured Google OAuth client IDs from Django settings."""
    ids: set[str] = set()
    single = getattr(settings, "GOOGLE_CLIENT_ID", "") or ""
    if isinstance(single, str) and single.strip():
        ids.add(single.strip())
    many = getattr(settings, "GOOGLE_CLIENT_IDS", None) or []
    if isinstance(many, (list, tuple, set)):
        for item in many:
            if isinstance(item, str) and item.strip():
                ids.add(item.strip())
    return ids


def _is_truthy(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"true", "1", "yes"}
    return False


def verify_google_credentials(
    id_token: Optional[str] = None,
    access_token: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Verify a Google `id_token` (or `access_token` fallback) with Google's OAuth endpoints
    and return normalized user info (`email`, `name`, `picture`).
    """
    id_tok = (id_token or "").strip()
    acc_tok = (access_token or "").strip()
    if not id_tok and not acc_tok:
        raise serializers.ValidationError({"detail": "A Google id_token or access_token is required."})

    payload: Optional[Dict[str, Any]] = None

    if id_tok:
        try:
            resp = requests.get(GOOGLE_TOKENINFO_URL, params={"id_token": id_tok}, timeout=8)
            if resp.status_code == 200:
                payload = resp.json()
        except requests.RequestException as exc:
            if not acc_tok:
                raise serializers.ValidationError(
                    {"detail": f"Unable to verify Google token: {exc}"}
                )

    if payload is None and acc_tok:
        try:
            resp = requests.get(
                GOOGLE_USERINFO_URL,
                headers={"Authorization": f"Bearer {acc_tok}"},
                timeout=8,
            )
            if resp.status_code == 200:
                payload = resp.json()
        except requests.RequestException as exc:
            raise serializers.ValidationError(
                {"detail": f"Unable to verify Google access token: {exc}"}
            )

    if not isinstance(payload, dict) or not payload.get("email"):
        raise serializers.ValidationError({"detail": "Invalid or expired Google token."})

    if not _is_truthy(payload.get("email_verified")):
        raise serializers.ValidationError({"detail": "Google email address is not verified."})

    allowed_ids = _allowed_google_client_ids()
    if allowed_ids and id_tok:
        aud = str(payload.get("aud") or "").strip()
        azp = str(payload.get("azp") or "").strip()
        if aud not in allowed_ids and azp not in allowed_ids:
            raise serializers.ValidationError({"detail": "Google token audience mismatch."})

    return {
        "email": str(payload["email"]).strip().lower(),
        "name": str(payload.get("name") or "").strip(),
        "picture": str(payload.get("picture") or "").strip(),
    }


def authenticate_or_create_google_user(
    id_token: Optional[str] = None,
    access_token: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Verify Google credentials, find or create the matching User, enforce account
    status rules, and return JWT access/refresh tokens.
    """
    info = verify_google_credentials(id_token=id_token, access_token=access_token)
    email = info["email"]

    user = User.objects.filter(email__iexact=email).first()
    created = False
    if user is None:
        user = User.objects.create_user(email=email)
        user.set_unusable_password()
        user.is_active = True
        user.save(update_fields=["password", "is_active"])
        created = True
    else:
        if user.is_staff or user.is_superuser:
            raise serializers.ValidationError({
                "detail": "Admin users cannot log in through this endpoint.",
                "code": "ADMIN_LOGIN_NOT_ALLOWED",
            })
        profile = getattr(user, "profile", None)
        coach_profile = getattr(user, "coach_profile", None)
        if (profile and profile.status == "blocked") or (
            coach_profile and coach_profile.status == "blocked"
        ):
            raise serializers.ValidationError({
                "detail": "Your account has been suspended or blocked.",
                "code": "ACCOUNT_BLOCKED",
            })
        if not user.is_active:
            user.is_active = True
            user.save(update_fields=["is_active"])

    refresh = RefreshToken.for_user(user)
    return {
        "access": str(refresh.access_token),
        "refresh": str(refresh),
        "is_new_user": created,
    }
