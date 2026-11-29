from typing import Any, Dict
from django.utils import timezone
from django.db.models import Avg, Count, Q
from apps.ai.models import (
    AITriggerLog,
    AIRule,
    AIPersonalitySetting,
    AIQuickSetting,
    DailyWisdomQuote,
    MilestoneDay
)


def get_ai_stats_overview() -> Dict[str, Any]:
    """
    Compute aggregate statistics for the AI Control Panel stats cards:
    - AI Triggers Today
    - Success Rate
    - Active Rules
    - Average Response Time
    """
    now = timezone.now()
    today = now.date()

    # Query today's triggers
    today_logs = AITriggerLog.objects.filter(created_at__date=today)
    today_count = today_logs.count()

    if today_count > 0:
        agg = today_logs.aggregate(
            success_count=Count('id', filter=Q(is_success=True)),
            avg_response_time=Avg('response_time_seconds')
        )
        success_count = agg['success_count'] or 0
        success_rate_raw = round((success_count / today_count) * 100.0, 1)
        avg_resp_raw = round(agg['avg_response_time'] or 0.0, 2)
    else:
        # Fallback to recent history (all logs) if no triggers today yet
        all_logs = AITriggerLog.objects.all()
        all_count = all_logs.count()
        if all_count > 0:
            agg = all_logs.aggregate(
                success_count=Count('id', filter=Q(is_success=True)),
                avg_response_time=Avg('response_time_seconds')
            )
            success_count = agg['success_count'] or 0
            success_rate_raw = round((success_count / all_count) * 100.0, 1)
            avg_resp_raw = round(agg['avg_response_time'] or 0.0, 2)
        else:
            success_rate_raw = 100.0
            avg_resp_raw = 0.0

    # Calculate active rules:
    # 1) AIRule model active entries
    # 2) Enabled quick setting features (daily_wisdom, follow_up_milestone_messages, emotional_detection)
    # 3) Configured milestone days
    db_active_rules = AIRule.objects.filter(is_active=True).count()
    quick_settings = AIQuickSetting.get_settings()
    active_quick_toggles = sum([
        1 if quick_settings.daily_wisdom else 0,
        1 if quick_settings.follow_up_milestone_messages else 0,
        1 if quick_settings.emotional_detection else 0,
    ])
    milestone_rules_count = MilestoneDay.objects.count()

    total_active_rules = db_active_rules + active_quick_toggles + milestone_rules_count

    return {
        "ai_triggers_today": today_count,
        "success_rate": f"{int(round(success_rate_raw))}%",
        "success_rate_raw": success_rate_raw,
        "active_rules": total_active_rules,
        "average_response_time": f"{avg_resp_raw:.1f}s",
        "average_response_time_raw": avg_resp_raw
    }


def get_ai_control_panel_overview_data() -> Dict[str, Any]:
    """
    Retrieve all configuration, stats, quotes, and milestone records
    for rendering the full AI Control Panel dashboard.
    """
    stats = get_ai_stats_overview()
    personality = AIPersonalitySetting.get_settings()
    quick = AIQuickSetting.get_settings()
    daily_quotes = DailyWisdomQuote.objects.all().order_by('-date')[:30]
    milestone_days = MilestoneDay.objects.all().order_by('day')

    return {
        "stats": stats,
        "personality_settings": personality,
        "quick_settings": quick,
        "daily_wisdom_quotes": daily_quotes,
        "milestone_days": milestone_days
    }
