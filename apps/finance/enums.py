from typing import Any, Dict, Optional
from django.db import models


class UserPlanFeature(models.TextChoices):
    DAILY_WISDOM = 'daily_wisdom', 'Daily Wisdom'
    JOURNAL_ENTRIES = 'journal_entries', 'Journal Entries'
    GROUP_JOINING = 'group_joining', 'Group Joining'


class CoachPlanFeature(models.TextChoices):
    GROUP_JOINING = 'group_joining', 'Group Joining'
    COLD_START_MESSAGES = 'cold_start_messages', 'Cold Start Messages'
    EARNINGS_PAYOUTS = 'earnings_payouts', "Earning's Payouts"


class PlanFeature(models.TextChoices):
    DAILY_WISDOM = 'daily_wisdom', 'Daily Wisdom'
    JOURNAL_ENTRIES = 'journal_entries', 'Journal Entries'
    GROUP_JOINING = 'group_joining', 'Group Joining'
    COLD_START_MESSAGES = 'cold_start_messages', 'Cold Start Messages'
    EARNINGS_PAYOUTS = 'earnings_payouts', "Earning's Payouts"


FEATURE_CONFIG: Dict[str, Dict[str, Any]] = {
    PlanFeature.DAILY_WISDOM.value: {
        'key': PlanFeature.DAILY_WISDOM.value,
        'label': str(PlanFeature.DAILY_WISDOM.label),
        'supports_uses_limit': False,
        'description': 'Daily Wisdom (From N/C Tracker) - Yes/No Toggle',
    },
    PlanFeature.JOURNAL_ENTRIES.value: {
        'key': PlanFeature.JOURNAL_ENTRIES.value,
        'label': str(PlanFeature.JOURNAL_ENTRIES.label),
        'supports_uses_limit': True,
        'description': 'Journal Entries - Yes/No Toggle + Number Input Box (allowed number of entries)',
    },
    PlanFeature.GROUP_JOINING.value: {
        'key': PlanFeature.GROUP_JOINING.value,
        'label': str(PlanFeature.GROUP_JOINING.label),
        'supports_uses_limit': True,
        'description': 'Group Joining - Yes/No Toggle + Number Input Box (allowed groups to join)',
    },
    PlanFeature.COLD_START_MESSAGES.value: {
        'key': PlanFeature.COLD_START_MESSAGES.value,
        'label': str(PlanFeature.COLD_START_MESSAGES.label),
        'supports_uses_limit': True,
        'description': 'Cold Start Messages - Yes/No Toggle + Number Input Box (allowed cold start messages to send)',
    },
    PlanFeature.EARNINGS_PAYOUTS.value: {
        'key': PlanFeature.EARNINGS_PAYOUTS.value,
        'label': str(PlanFeature.EARNINGS_PAYOUTS.label),
        'supports_uses_limit': True,
        'description': "Earning's Payouts - Yes/No Toggle + Number Input Box (allowed payouts to request)",
    },
}

ALLOWED_PLAN_FEATURES: Dict[str, Dict[str, str]] = {
    'USER': {
        UserPlanFeature.DAILY_WISDOM.value: str(UserPlanFeature.DAILY_WISDOM.label),
        UserPlanFeature.JOURNAL_ENTRIES.value: str(UserPlanFeature.JOURNAL_ENTRIES.label),
        UserPlanFeature.GROUP_JOINING.value: str(UserPlanFeature.GROUP_JOINING.label),
    },
    'COACH': {
        CoachPlanFeature.GROUP_JOINING.value: str(CoachPlanFeature.GROUP_JOINING.label),
        CoachPlanFeature.COLD_START_MESSAGES.value: str(CoachPlanFeature.COLD_START_MESSAGES.label),
        CoachPlanFeature.EARNINGS_PAYOUTS.value: str(CoachPlanFeature.EARNINGS_PAYOUTS.label),
    },
}


def normalize_feature_name_or_key(raw_value: str) -> Optional[str]:
    """
    Normalizes feature names, slugs, or alias strings into a canonical feature key.
    """
    if not raw_value or not isinstance(raw_value, str):
        return None

    clean = raw_value.strip().lower()
    clean = clean.replace('’', "'").replace("'", "")
    clean = clean.replace(' ', '_').replace('-', '_')

    alias_map = {
        'daily_wisdom': PlanFeature.DAILY_WISDOM.value,
        'wisdom': PlanFeature.DAILY_WISDOM.value,
        'journal_entries': PlanFeature.JOURNAL_ENTRIES.value,
        'journal_entry': PlanFeature.JOURNAL_ENTRIES.value,
        'journal': PlanFeature.JOURNAL_ENTRIES.value,
        'group_joining': PlanFeature.GROUP_JOINING.value,
        'group_join': PlanFeature.GROUP_JOINING.value,
        'groups': PlanFeature.GROUP_JOINING.value,
        'cold_start_messages': PlanFeature.COLD_START_MESSAGES.value,
        'cold_start_message': PlanFeature.COLD_START_MESSAGES.value,
        'cold_start': PlanFeature.COLD_START_MESSAGES.value,
        'cold_messages': PlanFeature.COLD_START_MESSAGES.value,
        'earnings_payouts': PlanFeature.EARNINGS_PAYOUTS.value,
        'earning_payouts': PlanFeature.EARNINGS_PAYOUTS.value,
        'earnings_payout': PlanFeature.EARNINGS_PAYOUTS.value,
        'earning_payout': PlanFeature.EARNINGS_PAYOUTS.value,
        'payouts': PlanFeature.EARNINGS_PAYOUTS.value,
    }
    return alias_map.get(clean)
