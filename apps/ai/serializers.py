from rest_framework import serializers
from .models import (
    AIPersonalitySetting,
    AIQuickSetting,
    DailyWisdomQuote,
    MilestoneDay,
    AITriggerLog,
    AIRule,
    AIReport
)
from apps.accounts.utils import build_absolute_avatar_url


class AIPersonalitySettingSerializer(serializers.ModelSerializer):
    class Meta:
        model = AIPersonalitySetting
        fields = [
            'tone',
            'empathy_level',
            'custom_instructions',
            'updated_at'
        ]
        read_only_fields = ['updated_at']

    def validate_empathy_level(self, value):
        if value < 0 or value > 100:
            raise serializers.ValidationError("Empathy level must be between 0 and 100.")
        return value


class AIQuickSettingSerializer(serializers.ModelSerializer):
    class Meta:
        model = AIQuickSetting
        fields = [
            'daily_wisdom',
            'follow_up_milestone_messages',
            'emotional_detection',
            'daily_wisdom_source',
            'updated_at'
        ]
        read_only_fields = ['updated_at']


class DailyWisdomQuoteSerializer(serializers.ModelSerializer):
    class Meta:
        model = DailyWisdomQuote
        fields = [
            'id',
            'date',
            'quote',
            'created_at',
            'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def validate_quote(self, value):
        if not value or not value.strip():
            raise serializers.ValidationError("Quote content cannot be empty.")
        return value.strip()


class MilestoneDaySerializer(serializers.ModelSerializer):
    class Meta:
        model = MilestoneDay
        fields = [
            'id',
            'day',
            'quote',
            'created_at',
            'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def validate_day(self, value):
        if value < 0:
            raise serializers.ValidationError("Milestone day must be a non-negative integer.")
        return value

    def validate_quote(self, value):
        if not value or not value.strip():
            raise serializers.ValidationError("Quote content cannot be empty.")
        return value.strip()


class AITriggerLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = AITriggerLog
        fields = [
            'id',
            'user',
            'trigger_type',
            'is_success',
            'response_time_seconds',
            'metadata',
            'created_at'
        ]
        read_only_fields = ['id', 'created_at']


class AIRuleSerializer(serializers.ModelSerializer):
    class Meta:
        model = AIRule
        fields = [
            'id',
            'name',
            'rule_type',
            'is_active',
            'description',
            'created_at',
            'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class AIStatsOverviewSerializer(serializers.Serializer):
    ai_triggers_today = serializers.IntegerField(
        help_text="Total number of AI triggers executed today"
    )
    success_rate = serializers.CharField(
        help_text="Success percentage string formatted, e.g. 85%"
    )
    success_rate_raw = serializers.FloatField(
        help_text="Numeric success rate percentage (0.0 - 100.0)"
    )
    active_rules = serializers.IntegerField(
        help_text="Count of active automation rules and features"
    )
    average_response_time = serializers.CharField(
        help_text="Average response time formatted string, e.g. 1.2s"
    )
    average_response_time_raw = serializers.FloatField(
        help_text="Numeric average response time in seconds"
    )


class AIControlPanelOverviewSerializer(serializers.Serializer):
    stats = AIStatsOverviewSerializer()
    personality_settings = AIPersonalitySettingSerializer()
    quick_settings = AIQuickSettingSerializer()
    daily_wisdom_quotes = DailyWisdomQuoteSerializer(many=True)
    milestone_days = MilestoneDaySerializer(many=True)


class AIReportSerializer(serializers.ModelSerializer):
    user_id = serializers.UUIDField(source='user.id', read_only=True)
    user_email = serializers.EmailField(source='user.email', read_only=True)
    profile_name = serializers.SerializerMethodField()
    avatar = serializers.SerializerMethodField()

    class Meta:
        model = AIReport
        fields = [
            'id',
            'user_id',
            'user_email',
            'profile_name',
            'avatar',
            'user_type',
            'message',
            'reported_item_type',
            'reported_item_id',
            'is_resolved',
            'is_warned',
            'is_blocked',
            'resolution_note',
            'resolved_at',
            'created_at',
            'updated_at'
        ]
        read_only_fields = [
            'id',
            'user_id',
            'user_email',
            'profile_name',
            'avatar',
            'is_resolved',
            'is_warned',
            'is_blocked',
            'resolved_at',
            'created_at',
            'updated_at'
        ]

    def get_profile_name(self, obj):
        user = obj.user
        if obj.user_type == 'coach' and hasattr(user, 'coach_profile') and user.coach_profile and user.coach_profile.name:
            return user.coach_profile.name
        if hasattr(user, 'profile') and user.profile and user.profile.full_name:
            return user.profile.full_name
        return getattr(user, 'username', None) or user.email

    def get_avatar(self, obj):
        user = obj.user
        avatar = None
        if obj.user_type == 'coach' and hasattr(user, 'coach_profile') and user.coach_profile:
            avatar = user.coach_profile.avatar
        elif hasattr(user, 'profile') and user.profile:
            avatar = user.profile.avatar

        return build_absolute_avatar_url(avatar, self.context)


class AIReportCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = AIReport
        fields = [
            'user',
            'user_type',
            'message',
            'reported_item_type',
            'reported_item_id'
        ]

    def validate_message(self, value):
        if not value or not value.strip():
            raise serializers.ValidationError("Report message cannot be empty.")
        return value.strip()


class AIReportStatusUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = AIReport
        fields = ['is_resolved', 'resolution_note']


class AIReportResolveSerializer(serializers.Serializer):
    resolution_note = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        help_text="Optional admin note explaining resolution or action taken"
    )


class AIReportWarnSerializer(serializers.Serializer):
    message = serializers.CharField(
        required=True,
        allow_blank=False,
        help_text="Warning message to send to the user's email"
    )
    subject = serializers.CharField(
        required=False,
        allow_blank=True,
        default="Account Policy Warning - Coach Pearl",
        help_text="Optional subject line for the email"
    )

    def validate_message(self, value):
        if not value or not value.strip():
            raise serializers.ValidationError("Warning message cannot be empty.")
        return value.strip()



