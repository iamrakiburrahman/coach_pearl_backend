from typing import Any, Dict
from apps.ai.models import AIPersonalitySetting, AIQuickSetting


def get_ai_personality_setting() -> AIPersonalitySetting:
    """
    Retrieve the singleton AI Personality and Tone setting instance.
    """
    return AIPersonalitySetting.get_settings()


def update_ai_personality_setting(data: Dict[str, Any], partial: bool = True) -> AIPersonalitySetting:
    """
    Update the singleton AI Personality and Tone setting instance.
    """
    instance = get_ai_personality_setting()
    if 'tone' in data:
        instance.tone = data['tone']
    if 'empathy_level' in data:
        instance.empathy_level = data['empathy_level']
    if 'custom_instructions' in data:
        instance.custom_instructions = data['custom_instructions']
    instance.save()
    return instance


def get_ai_quick_setting() -> AIQuickSetting:
    """
    Retrieve the singleton AI Quick Setting instance.
    """
    return AIQuickSetting.get_settings()


def update_ai_quick_setting(data: Dict[str, Any], partial: bool = True) -> AIQuickSetting:
    """
    Update the singleton AI Quick Setting instance.
    """
    instance = get_ai_quick_setting()
    if 'daily_wisdom' in data:
        instance.daily_wisdom = data['daily_wisdom']
    if 'follow_up_milestone_messages' in data:
        instance.follow_up_milestone_messages = data['follow_up_milestone_messages']
    if 'emotional_detection' in data:
        instance.emotional_detection = data['emotional_detection']
    if 'daily_wisdom_source' in data:
        instance.daily_wisdom_source = data['daily_wisdom_source']
    instance.save()
    return instance
