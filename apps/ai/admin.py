from django.contrib import admin
from .models import (
    AIPersonalitySetting,
    AIQuickSetting,
    DailyWisdomQuote,
    MilestoneDay,
    AITriggerLog,
    AIRule,
    AIReport
)
from unfold.admin import ModelAdmin


@admin.register(AIPersonalitySetting)
class AIPersonalitySettingAdmin(ModelAdmin):
    list_display = ('tone', 'empathy_level', 'updated_at')


@admin.register(AIQuickSetting)
class AIQuickSettingAdmin(ModelAdmin):
    list_display = (
        'daily_wisdom',
        'follow_up_milestone_messages',
        'emotional_detection',
        'daily_wisdom_source',
        'updated_at'
    )


@admin.register(DailyWisdomQuote)
class DailyWisdomQuoteAdmin(admin.ModelAdmin):
    list_display = ('date', 'quote', 'created_at')
    search_fields = ('quote',)
    list_filter = ('date',)


@admin.register(MilestoneDay)
class MilestoneDayAdmin(admin.ModelAdmin):
    list_display = ('day', 'quote', 'created_at')
    search_fields = ('quote',)
    ordering = ('day',)


@admin.register(AITriggerLog)
class AITriggerLogAdmin(admin.ModelAdmin):
    list_display = ('trigger_type', 'is_success', 'response_time_seconds', 'user', 'created_at')
    list_filter = ('is_success', 'trigger_type', 'created_at')
    search_fields = ('trigger_type',)


@admin.register(AIRule)
class AIRuleAdmin(admin.ModelAdmin):
    list_display = ('name', 'rule_type', 'is_active', 'updated_at')
    list_filter = ('is_active', 'rule_type')
    search_fields = ('name', 'description')


@admin.register(AIReport)
class AIReportAdmin(ModelAdmin):
    list_display = ('user', 'user_type', 'is_resolved', 'created_at')
    list_filter = ('user_type', 'is_resolved', 'created_at')
    search_fields = ('user__email', 'message', 'reported_item_id')

