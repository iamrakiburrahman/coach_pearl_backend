import logging
import uuid
from typing import Optional, List, Dict, Any
from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import ValidationError, NotFound

from apps.coaches.models import (
    CoachProfile,
    CoachFollowUp,
    FollowUpFrequency,
    FREQUENCY_DAYS_MAP,
    MIN_FOLLOW_UP_DAYS,
    MAX_FOLLOW_UP_DAYS,
    frequency_display_label,
    frequency_from_days,
    normalize_frequency,
    parse_days_from_frequency,
)

logger = logging.getLogger(__name__)


def get_available_follow_up_frequencies(coach_profile: Optional[CoachProfile] = None) -> List[Dict[str, Any]]:
    """
    Returns list of all available follow-up frequency choices.
    If coach_profile is provided, includes whether each frequency is configured and its message.
    """
    configured_map = {}
    if coach_profile:
        follow_ups = CoachFollowUp.objects.filter(coach=coach_profile)
        for fu in follow_ups:
            configured_map[fu.frequency] = {
                "id": str(fu.id),
                "message": fu.message,
                "is_active": fu.is_active,
                "updated_at": fu.updated_at
            }

    results = []
    preset_values = set()
    for value, label in FollowUpFrequency.choices:
        preset_values.add(value)
        entry = {
            "value": value,
            "label": label,
            "days": FREQUENCY_DAYS_MAP.get(value, 0),
            "is_configured": value in configured_map,
            "configured_follow_up": configured_map.get(value, None)
        }
        results.append(entry)

    # Include any custom day schedules the coach already configured (e.g. 1_days).
    for value, configured in configured_map.items():
        if value in preset_values:
            continue
        results.append({
            "value": value,
            "label": frequency_display_label(value),
            "days": parse_days_from_frequency(value) or 0,
            "is_configured": True,
            "configured_follow_up": configured,
        })
    return results


def list_coach_follow_ups(coach_profile: CoachProfile, frequency: Optional[str] = None):
    """
    List follow-up configurations for the given coach profile.
    Can be filtered by frequency.
    """
    qs = CoachFollowUp.objects.filter(coach=coach_profile)
    if frequency:
        normalized = normalize_frequency(frequency)
        qs = qs.filter(frequency=normalized)
    return qs.order_by('created_at')


def get_coach_follow_up_by_id(coach_profile: CoachProfile, follow_up_id: uuid.UUID) -> CoachFollowUp:
    """
    Retrieve a specific coach follow-up by ID ensuring it belongs to the coach.
    """
    try:
        return CoachFollowUp.objects.get(id=follow_up_id, coach=coach_profile)
    except CoachFollowUp.DoesNotExist:
        raise NotFound("Follow-up configuration not found.")


def validate_and_normalize_frequency(frequency_raw: str) -> str:
    """
    Validates and normalizes raw frequency into `{n}_days` (or a legacy preset key).

    Any day count from MIN_FOLLOW_UP_DAYS..MAX_FOLLOW_UP_DAYS is accepted
    (e.g. 1, 2, 15), not only the old fixed presets.
    """
    if frequency_raw is None or str(frequency_raw).strip() == '':
        raise ValidationError({'frequency': 'This field is required.'})

    normalized = normalize_frequency(str(frequency_raw))
    days = parse_days_from_frequency(normalized)
    if days is None:
        raise ValidationError(
            f"Invalid frequency '{frequency_raw}'. "
            f"Use a day count like 1, 2, 7, 30 or values such as '15_days'."
        )
    if days < MIN_FOLLOW_UP_DAYS or days > MAX_FOLLOW_UP_DAYS:
        raise ValidationError(
            f"Frequency days must be between {MIN_FOLLOW_UP_DAYS} and {MAX_FOLLOW_UP_DAYS}."
        )
    # Keep legacy preset keys (6_months, etc.) stable; otherwise store `{n}_days`.
    if normalized in FREQUENCY_DAYS_MAP:
        return normalized
    return frequency_from_days(days)


@transaction.atomic
def save_coach_follow_up(
    coach_profile: CoachProfile,
    frequency: str,
    message: str,
    is_active: bool = True
) -> CoachFollowUp:
    """
    Creates or updates (upserts) a follow-up message configuration for a single frequency.
    A frequency has one follow-up message per coach.
    """
    norm_freq = validate_and_normalize_frequency(frequency)
    clean_message = message.strip()
    if not clean_message:
        raise ValidationError({"message": "Follow-up message text cannot be empty."})

    follow_up, created = CoachFollowUp.objects.update_or_create(
        coach=coach_profile,
        frequency=norm_freq,
        defaults={
            "message": clean_message,
            "is_active": is_active,
        }
    )
    action = "Created" if created else "Updated"
    logger.info(f"{action} follow-up for Coach {coach_profile.id}, frequency={norm_freq}")
    return follow_up


@transaction.atomic
def save_bulk_coach_follow_ups(
    coach_profile: CoachProfile,
    frequencies: List[str],
    message: str,
    is_active: bool = True
) -> List[CoachFollowUp]:
    """
    Creates or updates follow-up configurations across multiple frequencies with the given message.
    """
    if not frequencies:
        raise ValidationError({"frequencies": "At least one frequency must be selected."})

    clean_message = message.strip()
    if not clean_message:
        raise ValidationError({"message": "Follow-up message text cannot be empty."})

    results = []
    for freq in frequencies:
        norm_freq = validate_and_normalize_frequency(freq)
        follow_up, created = CoachFollowUp.objects.update_or_create(
            coach=coach_profile,
            frequency=norm_freq,
            defaults={
                "message": clean_message,
                "is_active": is_active,
            }
        )
        results.append(follow_up)

    logger.info(f"Saved bulk follow-ups for Coach {coach_profile.id} for {len(results)} frequencies.")
    return results


@transaction.atomic
def update_coach_follow_up(
    coach_profile: CoachProfile,
    follow_up_id: uuid.UUID,
    message: Optional[str] = None,
    is_active: Optional[bool] = None
) -> CoachFollowUp:
    """
    Updates the message or is_active status of an existing coach follow up.
    """
    follow_up = get_coach_follow_up_by_id(coach_profile, follow_up_id)
    if message is not None:
        clean_message = message.strip()
        if not clean_message:
            raise ValidationError({"message": "Follow-up message text cannot be empty."})
        follow_up.message = clean_message

    if is_active is not None:
        follow_up.is_active = is_active

    follow_up.save()
    logger.info(f"Updated follow-up {follow_up.id} for Coach {coach_profile.id}")
    return follow_up


@transaction.atomic
def delete_coach_follow_up(coach_profile: CoachProfile, follow_up_id: uuid.UUID) -> bool:
    """
    Deletes an existing follow-up configuration for a coach.
    """
    follow_up = get_coach_follow_up_by_id(coach_profile, follow_up_id)
    follow_up.delete()
    logger.info(f"Deleted follow-up {follow_up_id} for Coach {coach_profile.id}")
    return True
