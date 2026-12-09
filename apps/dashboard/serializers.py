from decimal import Decimal
from rest_framework import serializers
from django.utils import timezone
from apps.accounts.models import User
from apps.user.models import UserProfile
from apps.coaches.models import (
    BookingSession, CoachProfile, PayoutRequest, WalletTransaction, CoachWallet,
    BiddingSession, BiddingSlot, CoachBid, BiddingLotteryTicket, BiddingTicketPurchase
)
from apps.coaches.enums import Specialty
from apps.finance.models import ServicePayment, Plan, Discount
from apps.main.models import NotificationSetting, Notification, Report, AdminNotification
from apps.accounts.utils import build_absolute_avatar_url, AbsoluteAvatarField

class DashboardUserSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()
    avatar = serializers.SerializerMethodField()
    status = serializers.SerializerMethodField()
    no_contact_days = serializers.SerializerMethodField()
    join_date = serializers.SerializerMethodField()
    last_active = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            'id',
            'full_name',
            'email',
            'avatar',
            'status',
            'no_contact_days',
            'join_date',
            'last_active'
        ]

    def get_full_name(self, obj):
        if hasattr(obj, 'profile') and obj.profile:
            return obj.profile.full_name
        return None

    def get_avatar(self, obj):
        if hasattr(obj, 'profile') and obj.profile and obj.profile.avatar:
            return build_absolute_avatar_url(obj.profile.avatar, self.context)
        return None

    def get_status(self, obj):
        if hasattr(obj, 'profile') and obj.profile:
            # Return status capitalized to match design (e.g. Active, Flagged, Blocked)
            status_val = obj.profile.status
            if status_val:
                return status_val.capitalize()
        return "Active"

    def get_no_contact_days(self, obj):
        if not hasattr(obj, 'profile') or not obj.profile:
            return "0 Days"
        
        # Use prefetched active timers if available, otherwise fetch from db
        active_timers = getattr(obj.profile, 'active_timers', None)
        if active_timers is None:
            timer = obj.profile.timers.filter(completed=False).first()
        else:
            timer = active_timers[0] if active_timers else None
            
        if not timer or not timer.started_at:
            return "0 Days"
        
        now = timezone.now()
        diff = now - timer.started_at
        days = abs(diff.days)
        return f"{days} Days"

    def get_join_date(self, obj):
        date_val = obj.joined_at or obj.created_at
        if date_val:
            return date_val.strftime('%d/%m/%Y')
        return None

    def get_last_active(self, obj):
        if not obj.last_login:
            return "Never"
        
        now = timezone.now()
        diff = now - obj.last_login
        seconds = diff.total_seconds()
        
        if seconds < 60:
            return "Just now"
        
        minutes = seconds / 60
        if minutes < 60:
            val = int(minutes)
            return f"{val} Mins Ago" if val != 1 else "1 Min Ago"
            
        hours = minutes / 60
        if hours < 24:
            val = int(hours)
            return f"{val} Hours Ago" if val != 1 else "1 Hour Ago"
            
        days = diff.days
        if days == 1:
            return "1 Day Ago"
            
        return f"{days} Days Ago"

class UserStatusUpdateSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=UserProfile.ProfileStatus.choices)

class UserManagementStatsSerializer(serializers.Serializer):
    total_users = serializers.IntegerField()
    active_today = serializers.IntegerField()
    flagged = serializers.IntegerField()
    blocked = serializers.IntegerField()


from django.core.exceptions import ObjectDoesNotExist
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

class AdminTokenObtainPairSerializer(TokenObtainPairSerializer):
    def validate(self, attrs):
        email = attrs.get(self.username_field)
        try:
            user = User.objects.get(email=email)
            is_admin = (user.role == User.Roles.ADMIN or user.is_staff or user.is_superuser)
            if not is_admin:
                raise serializers.ValidationError({
                    'detail': 'Admin users only are allowed to login through this endpoint.',
                    'code': 'ADMIN_LOGIN_ONLY'
                })
        except ObjectDoesNotExist:
            pass

        data = dict(super().validate(attrs))
        if not isinstance(self.user, User):
            raise serializers.ValidationError({'detail': 'Authentication failed.'})
        role = self.user.role
        if role is None:
            role = str(User.Roles.ADMIN) if (self.user.is_staff or self.user.is_superuser) else ''
        data['role'] = str(role)
        data['email'] = str(self.user.email)
        return data

class UserDetailOverviewSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    full_name = serializers.CharField(allow_blank=True, allow_null=True)
    email = serializers.EmailField()
    avatar = serializers.SerializerMethodField()
    status = serializers.CharField(default="Active")
    join_date = serializers.SerializerMethodField()
    no_contact_days = serializers.IntegerField()
    total_sessions = serializers.IntegerField()
    total_spent = serializers.SerializerMethodField()
    last_active = serializers.CharField()
    activity_overview = serializers.JSONField()

    def get_avatar(self, obj):
        avatar = obj.get('avatar') if isinstance(obj, dict) else getattr(obj, 'avatar', None)
        return build_absolute_avatar_url(avatar, self.context)

    def get_join_date(self, obj):
        dt = obj.get('join_date')
        if dt:
            return dt.strftime('%d %B %Y').lstrip('0')
        return None

    def get_total_spent(self, obj):
        spent = obj.get('total_spent', 0.00)
        return f"${spent:.2f}"

class UserSessionSerializer(serializers.ModelSerializer):
    coach_name = serializers.SerializerMethodField()
    date_info = serializers.SerializerMethodField()
    price = serializers.SerializerMethodField()
    status = serializers.SerializerMethodField()

    class Meta:
        model = BookingSession
        fields = ['id', 'coach_name', 'date_info', 'price', 'status']

    def get_coach_name(self, obj):
        if obj.coach:
            return obj.coach.name or f"Coach {obj.coach.user.email.split('@')[0]}"
        return "Coach"

    def get_date_info(self, obj):
        if not obj.schedule or not obj.service:
            return ""
        start_time = obj.schedule.start_time
        duration = obj.service.duration
        service_title = obj.service.title
        
        date_str = start_time.strftime('%d %b %Y').lower().lstrip('0')
        return f"{date_str}, {duration} Mins ({service_title})"

    def get_price(self, obj):
        if obj.service:
            return f"${obj.service.price:.2f}"
        return "$0.00"

    def get_status(self, obj):
        status_map = {
            'COMPLETED': 'Complete',
            'PENDING': 'Pending',
            'CONFIRMED': 'Confirmed',
            'CANCELLED': 'Cancelled'
        }
        return status_map.get(obj.status.upper(), obj.status.capitalize())

class UserPaymentSerializer(serializers.ModelSerializer):
    coach_name = serializers.SerializerMethodField()
    date_info = serializers.SerializerMethodField()
    price = serializers.SerializerMethodField()
    status = serializers.SerializerMethodField()

    class Meta:
        model = ServicePayment
        fields = ['id', 'coach_name', 'date_info', 'price', 'status']

    def get_coach_name(self, obj):
        if obj.coach:
            return obj.coach.name or f"Coach {obj.coach.user.email.split('@')[0]}"
        return "Coach"

    def get_date_info(self, obj):
        date_val = obj.paid_at or (obj.booking.booked_at if obj.booking else timezone.now())
        date_str = date_val.strftime('%d %b %Y').lower().lstrip('0')
        method = obj.payment_method or "Stripe"
        if obj.booking and obj.booking.service:
            duration = obj.booking.service.duration
            title = obj.booking.service.title
            return f"{date_str}, {duration} Mins ({title}) - via {method.capitalize()}"
        return f"{date_str}, Paid via {method.capitalize()}"

    def get_price(self, obj):
        return f"${obj.amount:.2f}"

    def get_status(self, obj):
        status_map = {
            'SUCCEEDED': 'Complete',
            'SUCCESS': 'Complete',
            'PENDING': 'Pending',
            'FAILED': 'Failed'
        }
        return status_map.get(obj.status.upper(), obj.status.capitalize())


LEGACY_SPECIALTY_MAP = {
    "relationship_coaching": "Relationship Coaching",
    "life_coaching": "Life Coaching",
    "career_coaching": "Career Coaching",
    "health_wellness": "Health & Wellness",
    "divorce_support": "Divorce Support",
    "anxiety_stress": "Anxiety & Stress Management",
    "personal_growth": "Personal Growth",
    "communication_skills": "Communication Skills",
}

def get_user_friendly_specialty(key: str) -> str:
    if key in LEGACY_SPECIALTY_MAP:
        return LEGACY_SPECIALTY_MAP[key]
    if '_' in key:
        return key.replace('_', ' ').title()
    return key


class DashboardCoachSerializer(serializers.ModelSerializer):
    email = serializers.SerializerMethodField()
    avatar = serializers.SerializerMethodField()
    status = serializers.SerializerMethodField()
    specialties = serializers.SerializerMethodField()
    specialty = serializers.SerializerMethodField()
    sessions_count = serializers.IntegerField(source='current_month_sessions', read_only=True)
    earnings = serializers.SerializerMethodField()
    rating = serializers.SerializerMethodField()

    class Meta:
        model = CoachProfile
        fields = [
            'id',
            'name',
            'email',
            'avatar',
            'status',
            'specialties',
            'specialty',
            'sessions_count',
            'earnings',
            'rating',
            'total_reviews'
        ]

    def get_email(self, obj):
        return obj.user.email if obj.user else None

    def get_avatar(self, obj):
        return build_absolute_avatar_url(obj.avatar, self.context)

    def get_status(self, obj):
        return obj.status.capitalize() if obj.status else "Pending"

    def get_specialties(self, obj):
        if obj.specialties and isinstance(obj.specialties, list):
            return [get_user_friendly_specialty(s) for s in obj.specialties]
        return []

    def get_specialty(self, obj):
        if obj.specialties and isinstance(obj.specialties, list):
            return get_user_friendly_specialty(obj.specialties[0])
        return ""

    def get_earnings(self, obj):
        amount = getattr(obj, 'current_month_earnings', None)
        if amount is None or amount == 0:
            return "$0"
        if amount == int(amount):
            return f"${int(amount):,}"
        return f"${amount:,.2f}"

    def get_rating(self, obj):
        if obj.total_reviews == 0:
            return "N/A"
        return f"{obj.rating:.1f}"


class DashboardCoachPerformanceSerializer(serializers.ModelSerializer):
    email = serializers.SerializerMethodField()
    avatar = serializers.SerializerMethodField()
    specialty = serializers.SerializerMethodField()
    specialties = serializers.SerializerMethodField()
    plan = serializers.SerializerMethodField()
    sessions = serializers.IntegerField(source='completed_sessions_count', read_only=True)
    ratings = serializers.SerializerMethodField()
    rating = serializers.SerializerMethodField()
    earnings = serializers.SerializerMethodField()
    total_earnings = serializers.SerializerMethodField()

    class Meta:
        model = CoachProfile
        fields = [
            'id',
            'name',
            'avatar',
            'email',
            'specialty',
            'specialties',
            'plan',
            'sessions',
            'ratings',
            'rating',
            'total_reviews',
            'earnings',
            'total_earnings',
        ]

    def get_email(self, obj):
        return obj.user.email if obj.user else None

    def get_avatar(self, obj):
        return build_absolute_avatar_url(obj.avatar, self.context)

    def get_specialties(self, obj):
        if obj.specialties and isinstance(obj.specialties, list):
            return [get_user_friendly_specialty(s) for s in obj.specialties]
        return []

    def get_specialty(self, obj):
        if obj.specialties and isinstance(obj.specialties, list) and len(obj.specialties) > 0:
            return get_user_friendly_specialty(obj.specialties[0])
        return ""

    def get_plan(self, obj):
        plan_name = getattr(obj, 'active_plan_name', None)
        if plan_name:
            return plan_name
        return "Free"

    def get_ratings(self, obj):
        if obj.total_reviews == 0:
            return f"{float(obj.rating or 0.0):.1f} (0 Reviews)"
        review_text = "Review" if obj.total_reviews == 1 else "Reviews"
        return f"{float(obj.rating):.1f} ({obj.total_reviews} {review_text})"

    def get_rating(self, obj):
        return float(obj.rating or 0.0)

    def get_earnings(self, obj):
        amount = getattr(obj, 'total_earnings_sum', 0) or 0
        if amount == int(amount):
            return f"${int(amount):,}"
        return f"${amount:,.2f}"

    def get_total_earnings(self, obj):
        amount = getattr(obj, 'total_earnings_sum', 0) or 0
        return float(amount)


class CoachStatusUpdateSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=CoachProfile.CoachStatus.choices)


class CoachManagementStatsSerializer(serializers.Serializer):
    total_coaches = serializers.IntegerField()
    pending_approval = serializers.IntegerField()
    featured_slots = serializers.IntegerField()
    average_rating = serializers.FloatField()


from apps.coaches.serializers import CoachCertificationSerializer, AvailabilitySerializer

class DashboardCoachDetailSerializer(serializers.ModelSerializer):
    email = serializers.SerializerMethodField()
    avatar = AbsoluteAvatarField(read_only=True)
    status = serializers.SerializerMethodField()
    specialties = serializers.SerializerMethodField()
    certifications = CoachCertificationSerializer(many=True, read_only=True)
    availabilities = AvailabilitySerializer(many=True, read_only=True)
    phone_number = serializers.SerializerMethodField()

    class Meta:
        model = CoachProfile
        fields = [
            'id',
            'name',
            'email',
            'avatar',
            'status',
            'location',
            'years_of_experience',
            'specialties',
            'bio',
            'elevator_pitch',
            'certifications',
            'availabilities',
            'per_minute_rate',
            'per_text_rate',
            'cancellation_policy',
            'cancellation_prior',
            'phone_number',
        ]

    def get_email(self, obj):
        return obj.user.email if obj.user else None

    def get_status(self, obj):
        return obj.status.capitalize() if obj.status else "Pending"

    def get_specialties(self, obj):
        if obj.specialties and isinstance(obj.specialties, list):
            return [get_user_friendly_specialty(s) for s in obj.specialties]
        return []

    def get_phone_number(self, obj):
        # Fallback since phone_number was removed from model
        return getattr(obj.user, 'phone_number', None)


class CoachRejectSerializer(serializers.Serializer):
    reason = serializers.CharField(
        required=True,
        allow_blank=False,
        help_text="Reason/message for rejecting the coach application."
    )


class PolicyUpdateSerializer(serializers.Serializer):
    content = serializers.CharField(required=True, allow_blank=False)


class DashboardPlanStatSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    plan_name = serializers.CharField()
    type = serializers.CharField()
    price = serializers.CharField()
    currency = serializers.CharField()
    billing_cycle = serializers.CharField()
    active_subscriptions_last_30_days = serializers.IntegerField()
    revenue_last_30_days = serializers.CharField()


class DashboardSettingsSerializer(serializers.Serializer):
    session_commission = serializers.CharField()
    call_commission_percentage = serializers.CharField()
    text_commission_percentage = serializers.CharField()
    support_email = serializers.EmailField(allow_blank=True, required=False)
    subscription_plans = DashboardPlanStatSerializer(many=True)


class DashboardSettingsUpdateSerializer(serializers.Serializer):
    session_commission = serializers.DecimalField(
        max_digits=5,
        decimal_places=2,
        required=False,
        min_value=Decimal('0.00'),
        max_value=Decimal('100.00')
    )
    call_commission_percentage = serializers.DecimalField(
        max_digits=5,
        decimal_places=2,
        required=False,
        min_value=Decimal('0.00'),
        max_value=Decimal('100.00')
    )
    text_commission_percentage = serializers.DecimalField(
        max_digits=5,
        decimal_places=2,
        required=False,
        min_value=Decimal('0.00'),
        max_value=Decimal('100.00')
    )
    support_email = serializers.EmailField(required=False, allow_blank=False)

    def validate(self, attrs):
        if not attrs:
            raise serializers.ValidationError("At least one setting field must be provided.")
        return attrs


class NotificationSettingSerializer(serializers.ModelSerializer):
    class Meta:
        model = NotificationSetting
        fields = [
            'coach_message_received',
            'daily_wisdom_drop',
            'missed_session_alert',
            'coach_bidding_alerts',
            'updated_at'
        ]



class PushNotificationCreateSerializer(serializers.Serializer):
    description = serializers.CharField(required=True, allow_blank=False, help_text="Push notification content/description")
    poster = serializers.ImageField(required=False, allow_null=True, help_text="Optional poster image")
    title = serializers.CharField(required=False, allow_blank=True, default="Push Notification", help_text="Optional title")


class PushNotificationSerializer(serializers.ModelSerializer):
    description = serializers.CharField(source='body')

    class Meta:
        model = Notification
        fields = [
            'id',
            'title',
            'description',
            'poster',
            'type',
            'created_at'
        ]


class MarketAnalyticsStatsSerializer(serializers.Serializer):
    total_users = serializers.IntegerField()
    total_coaches = serializers.IntegerField()
    avg_session_per_user = serializers.FloatField()
    percent_in_crisis_mode = serializers.FloatField()


class ChartItemSerializer(serializers.Serializer):
    label = serializers.CharField()
    count = serializers.IntegerField()


class MarketAnalyticsUserSerializer(serializers.Serializer):
    age_groups = ChartItemSerializer(many=True)
    genders = ChartItemSerializer(many=True)
    emotional_states = ChartItemSerializer(many=True)


class LocationStatSerializer(serializers.Serializer):
    location = serializers.CharField()
    percentage = serializers.FloatField()
    count = serializers.IntegerField()


class MarketAnalyticsCoachSerializer(serializers.Serializer):
    locations = LocationStatSerializer(many=True)


class UserCoachGrowthQuerySerializer(serializers.Serializer):
    start_month = serializers.IntegerField(min_value=1, max_value=12, required=False)
    start_year = serializers.IntegerField(min_value=1900, max_value=2100, required=False)
    end_month = serializers.IntegerField(min_value=1, max_value=12, required=False)
    end_year = serializers.IntegerField(min_value=1900, max_value=2100, required=False)
    month_format = serializers.ChoiceField(choices=['name', 'iso', 'short'], default='name', required=False)


class UserCoachGrowthItemSerializer(serializers.Serializer):
    user = serializers.IntegerField()
    coach = serializers.IntegerField()
    users = serializers.IntegerField(required=False)
    coaches = serializers.IntegerField(required=False)
    month = serializers.IntegerField(required=False)
    year = serializers.IntegerField(required=False)
    month_name = serializers.CharField(required=False)
    iso_month = serializers.CharField(required=False)


class RevenueTrendQuerySerializer(serializers.Serializer):
    start_month = serializers.IntegerField(min_value=1, max_value=12, required=False)
    start_year = serializers.IntegerField(min_value=1900, max_value=2100, required=False)
    end_month = serializers.IntegerField(min_value=1, max_value=12, required=False)
    end_year = serializers.IntegerField(min_value=1900, max_value=2100, required=False)
    month_format = serializers.ChoiceField(choices=['name', 'iso', 'short'], default='name', required=False)


class RevenueTrendItemSerializer(serializers.Serializer):
    revenue = serializers.FloatField()
    total_revenue = serializers.FloatField()
    revenue_display = serializers.CharField()
    service_revenue = serializers.FloatField(required=False)
    subscription_revenue = serializers.FloatField(required=False)
    bidding_revenue = serializers.FloatField(required=False)
    month = serializers.IntegerField(required=False)
    year = serializers.IntegerField(required=False)
    month_name = serializers.CharField(required=False)
    iso_month = serializers.CharField(required=False)


class TopCoachPerformanceCardSerializer(serializers.Serializer):
    id = serializers.CharField()
    name = serializers.CharField()
    avatar = serializers.SerializerMethodField()
    rating = serializers.FloatField()
    sessions = serializers.IntegerField()
    sessions_display = serializers.CharField()
    earnings = serializers.FloatField()
    earnings_display = serializers.CharField()
    rank = serializers.IntegerField()
    rank_display = serializers.CharField()

    def get_avatar(self, obj):
        avatar = obj.get('avatar') if isinstance(obj, dict) else getattr(obj, 'avatar', None)
        return build_absolute_avatar_url(avatar, self.context)


class DashboardLastMonthStatsSerializer(serializers.Serializer):
    user_growth_percentage = serializers.FloatField()
    revenue_growth_percentage = serializers.FloatField()
    inactive_user_percentage = serializers.FloatField()
    conversion_rate_percentage = serializers.FloatField()
    active_user_count = serializers.IntegerField()


class DashboardActiveUsersBreakdownSerializer(serializers.Serializer):
    daily = serializers.IntegerField()
    weekly = serializers.IntegerField()
    monthly = serializers.IntegerField()


class FinancialChartQuerySerializer(serializers.Serializer):
    start_month = serializers.IntegerField(min_value=1, max_value=12, required=False)
    start_year = serializers.IntegerField(min_value=1900, max_value=2100, required=False)
    end_month = serializers.IntegerField(min_value=1, max_value=12, required=False)
    end_year = serializers.IntegerField(min_value=1900, max_value=2100, required=False)


class FinancialChartFieldSummarySerializer(serializers.Serializer):
    total = serializers.FloatField()
    total_display = serializers.CharField()
    average = serializers.FloatField()
    average_display = serializers.CharField()
    peak = serializers.FloatField()
    peak_display = serializers.CharField()


class FinancialChartSummarySerializer(serializers.Serializer):
    month_count = serializers.IntegerField()
    currency = serializers.CharField()
    is_placeholder = serializers.BooleanField()
    placeholder_fields = serializers.ListField(child=serializers.CharField())
    subscription = FinancialChartFieldSummarySerializer()
    pay_per_minute = FinancialChartFieldSummarySerializer()
    credit = FinancialChartFieldSummarySerializer()
    session = FinancialChartFieldSummarySerializer()
    grand_total = serializers.FloatField()
    grand_total_display = serializers.CharField()


class FinancialChartSeriesSerializer(serializers.Serializer):
    subscription = serializers.ListField(child=serializers.FloatField())
    pay_per_minute = serializers.ListField(child=serializers.FloatField())
    credit = serializers.ListField(child=serializers.FloatField())
    session = serializers.ListField(child=serializers.FloatField())


class FinancialChartItemSerializer(serializers.Serializer):
    month = serializers.IntegerField()
    year = serializers.IntegerField()
    month_name = serializers.CharField()
    iso_month = serializers.CharField()
    subscription = serializers.FloatField()
    subscription_display = serializers.CharField()
    pay_per_minute = serializers.FloatField()
    pay_per_minute_display = serializers.CharField()
    credit = serializers.FloatField()
    credit_display = serializers.CharField()
    session = serializers.FloatField()
    session_display = serializers.CharField()
    total = serializers.FloatField()
    total_display = serializers.CharField()


class FinancialChartResponseSerializer(serializers.Serializer):
    start_month = serializers.IntegerField()
    start_year = serializers.IntegerField()
    end_month = serializers.IntegerField()
    end_year = serializers.IntegerField()
    data = FinancialChartItemSerializer(many=True)
    series = FinancialChartSeriesSerializer()
    summary = FinancialChartSummarySerializer()


class DashboardAnalyticsStatsResponseSerializer(serializers.Serializer):
    last_month = DashboardLastMonthStatsSerializer()
    user_growth_percentage = serializers.FloatField()
    revenue_growth_percentage = serializers.FloatField()
    inactive_user_percentage = serializers.FloatField()
    conversion_rate_percentage = serializers.FloatField()
    active_users = DashboardActiveUsersBreakdownSerializer()
    daily_active_users = serializers.IntegerField()
    weekly_active_users = serializers.IntegerField()
    monthly_active_users = serializers.IntegerField()
    top_coaches = TopCoachPerformanceCardSerializer(many=True)
    total_users = serializers.IntegerField()
    signups = serializers.IntegerField()
    onboardings = serializers.IntegerField()
    started_no_contact_timer = serializers.IntegerField()
    contacted_coach = serializers.IntegerField()


class DashboardReportUserSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()
    avatar = serializers.SerializerMethodField()
    role = serializers.SerializerMethodField()
    status = serializers.SerializerMethodField()
    phone = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ['id', 'full_name', 'email', 'avatar', 'role', 'status', 'phone']

    def get_full_name(self, obj):
        if hasattr(obj, 'profile') and obj.profile and obj.profile.full_name:
            return obj.profile.full_name
        if hasattr(obj, 'coach_profile') and obj.coach_profile and obj.coach_profile.name:
            return obj.coach_profile.name
        return None

    def get_avatar(self, obj):
        if hasattr(obj, 'profile') and obj.profile and obj.profile.avatar:
            return build_absolute_avatar_url(obj.profile.avatar, self.context)
        if hasattr(obj, 'coach_profile') and obj.coach_profile and obj.coach_profile.avatar:
            return build_absolute_avatar_url(obj.coach_profile.avatar, self.context)
        return None

    def get_role(self, obj):
        if hasattr(obj, 'coach_profile') and obj.coach_profile:
            return 'coach'
        return getattr(obj, 'role', 'user')

    def get_status(self, obj):
        if hasattr(obj, 'profile') and getattr(obj.profile, 'status', None):
            return obj.profile.status
        if hasattr(obj, 'coach_profile') and getattr(obj.coach_profile, 'status', None):
            return obj.coach_profile.status
        return 'active' if getattr(obj, 'is_active', True) else 'inactive'

    def get_phone(self, obj):
        if hasattr(obj, 'profile') and getattr(obj.profile, 'phone', None):
            return obj.profile.phone
        return None


class DashboardReportSerializer(serializers.ModelSerializer):
    reporter = DashboardReportUserSerializer(read_only=True)
    reported_user = DashboardReportUserSerializer(read_only=True)
    status = serializers.SerializerMethodField()
    target_details = serializers.SerializerMethodField()

    class Meta:
        model = Report
        fields = [
            'id',
            'reporter',
            'reported_user',
            'target_source',
            'target_id',
            'target_details',
            'reason',
            'details',
            'status',
            'resolution_message',
            'resolved_at',
            'created_at'
        ]

    def get_status(self, obj):
        if obj.status:
            return obj.status.capitalize()
        return "Pending"

    def get_target_details(self, obj):
        target_source = (obj.target_source or '').upper()
        target_id = obj.target_id
        request = self.context.get('request')

        # 1. Post Target (also resolve legacy reports with "Reported from post <uuid>" in details)
        resolved_post_id = target_id if target_source == 'POST' and target_id else None
        if not resolved_post_id and target_source in ['USER', 'OTHER', ''] and obj.details:
            import re
            match = re.search(r'Reported from post\s+([0-9a-fA-F-]{8,})', str(obj.details), re.IGNORECASE)
            if match:
                resolved_post_id = match.group(1).strip()

        if resolved_post_id:
            try:
                from apps.social.models import Post
                post = Post.objects.select_related('user', 'user__profile').prefetch_related('media').filter(id=resolved_post_id).first()
                if not post:
                    from apps.groups.models import GroupPost
                    gp = (
                        GroupPost.objects.select_related('post', 'post__user', 'post__user__profile')
                        .prefetch_related('post__media')
                        .filter(id=resolved_post_id)
                        .first()
                    )
                    if gp:
                        post = gp.post
                if post:
                    author_user = post.user
                    author_name = "Anonymous"
                    author_avatar = None
                    if author_user:
                        author_name = getattr(getattr(author_user, 'profile', None), 'full_name', None) or author_user.email
                        if getattr(getattr(author_user, 'profile', None), 'avatar', None):
                            author_avatar = build_absolute_avatar_url(author_user.profile.avatar, self.context)

                    media_list = []
                    for m in post.media.all():
                        file_url = None
                        if m.file:
                            file_url = request.build_absolute_uri(m.file.url) if request else m.file.url
                        media_list.append({
                            "id": str(m.id),
                            "file": file_url,
                            "media_type": m.media_type
                        })

                    group_id = None
                    try:
                        from apps.groups.models import GroupPost
                        gp = GroupPost.objects.filter(post=post).only('group_id').first()
                        if gp:
                            group_id = str(gp.group_id)
                    except Exception:
                        group_id = None

                    return {
                        "type": "POST",
                        "id": str(post.id),
                        "post_id": str(post.id),
                        "group_id": group_id,
                        "caption": post.caption,
                        "visibility": post.visibility,
                        "comment_enabled": post.comment_enabled,
                        "like_count": post.like_count,
                        "comment_count": post.comment_count,
                        "created_at": post.created_at,
                        "author": {
                            "id": str(author_user.id) if author_user else None,
                            "name": author_name,
                            "email": author_user.email if author_user else None,
                            "avatar": author_avatar
                        },
                        "media": media_list
                    }
            except Exception:
                pass

        # 2. Comment Target
        if target_source == 'COMMENT' and target_id:
            try:
                from apps.social.models import Comment
                comment = Comment.objects.select_related('user', 'user__profile', 'post').filter(id=target_id).first()
                if comment:
                    author_user = comment.user
                    if comment.is_anonymous:
                        author_name = "Anonymous"
                        author_avatar = None
                        author_email = None
                    else:
                        author_name = "Unknown"
                        author_avatar = None
                        author_email = None
                        if author_user:
                            profile = getattr(author_user, 'profile', None)
                            author_name = (profile.full_name if profile and profile.full_name else None) or author_user.email
                            if profile and profile.avatar:
                                author_avatar = build_absolute_avatar_url(profile.avatar, self.context)
                            author_email = author_user.email

                    group_id = None
                    try:
                        from apps.groups.models import GroupPost
                        if comment.post_id:
                            gp = GroupPost.objects.filter(post_id=comment.post_id).only('group_id').first()
                            if gp:
                                group_id = str(gp.group_id)
                    except Exception:
                        group_id = None

                    return {
                        "type": "COMMENT",
                        "id": str(comment.id),
                        "comment_id": str(comment.id),
                        "content": comment.content,
                        "is_anonymous": comment.is_anonymous,
                        "created_at": comment.created_at,
                        "post_id": str(comment.post_id) if comment.post_id else None,
                        "group_id": group_id,
                        "post_caption": comment.post.caption[:150] if comment.post and comment.post.caption else None,
                        "author": {
                            "id": str(author_user.id) if author_user and not comment.is_anonymous else None,
                            "name": author_name,
                            "email": author_email,
                            "avatar": author_avatar
                        }
                    }
            except Exception:
                pass

        # 3. User / Coach Profile Target
        if target_source in ['USER', 'COACH'] or (target_source in ['', 'OTHER'] and not target_id and obj.reported_user):
            target_user = None
            if target_id:
                target_user = User.objects.filter(id=target_id).select_related('profile', 'coach_profile').first()
            if not target_user and obj.reported_user:
                target_user = obj.reported_user

            if target_user:
                name = None
                avatar = None
                bio = None
                phone = None
                specialty = None
                if hasattr(target_user, 'profile') and target_user.profile:
                    name = target_user.profile.full_name
                    avatar = build_absolute_avatar_url(target_user.profile.avatar, self.context)
                    bio = getattr(target_user.profile, 'bio', None)
                    phone = getattr(target_user.profile, 'phone', None)
                if hasattr(target_user, 'coach_profile') and target_user.coach_profile:
                    name = name or target_user.coach_profile.name
                    avatar = avatar or build_absolute_avatar_url(target_user.coach_profile.avatar, self.context)
                    bio = bio or getattr(target_user.coach_profile, 'bio', None)
                    specialty = getattr(target_user.coach_profile, 'specialty', None)

                return {
                    "type": "PROFILE",
                    "id": str(target_user.id),
                    "name": name or target_user.email,
                    "email": target_user.email,
                    "role": getattr(target_user, 'role', 'coach' if target_source == 'COACH' else 'user'),
                    "avatar": avatar,
                    "status": getattr(target_user, 'status', 'active'),
                    "phone": phone,
                    "bio": bio,
                    "specialty": specialty
                }

        # 4. Group Target
        if target_source == 'GROUP' and target_id:
            try:
                from apps.groups.models import Group
                group = Group.objects.filter(id=target_id).first()
                if group:
                    cover_url = None
                    if group.cover_image:
                        cover_url = request.build_absolute_uri(group.cover_image.url) if request else group.cover_image.url
                    return {
                        "type": "GROUP",
                        "id": str(group.id),
                        "name": group.name,
                        "description": group.description,
                        "privacy": group.privacy,
                        "member_count": group.member_count,
                        "cover_image": cover_url,
                        "created_at": group.created_at
                    }
            except Exception:
                pass

        return None


class DashboardReportResolveSerializer(serializers.Serializer):
    resolution_message = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        help_text="Message explaining the resolution of the report."
    )


class DashboardReportModerateSerializer(serializers.Serializer):
    action = serializers.ChoiceField(
        choices=[
            'remove_post',
            'remove_comment',
            'hide_post',
            'warn_user',
            'suspend_user',
            'block_user',
            'send_warning',
            'ban_from_group',
            'resolve',
            'remove_content',  # alias
        ],
        help_text="Moderation action to apply for this report.",
    )
    resolution_message = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        help_text="Optional note saved when the report is resolved.",
    )
    also_resolve = serializers.BooleanField(
        required=False,
        default=True,
        help_text="When true, marks the report resolved after moderation action.",
    )


class DashboardPayoutCoachSerializer(serializers.Serializer):
    id = serializers.UUIDField(read_only=True)
    user_id = serializers.UUIDField(read_only=True)
    name = serializers.CharField(read_only=True)
    email = serializers.CharField(read_only=True)
    rating = serializers.CharField(read_only=True)
    verified = serializers.BooleanField(read_only=True)


class DashboardPayoutRequestSerializer(serializers.ModelSerializer):
    coach = serializers.SerializerMethodField()
    processed_by = serializers.SerializerMethodField()

    class Meta:
        model = PayoutRequest
        fields = [
            'id',
            'coach',
            'amount',
            'currency',
            'status',
            'stripe_transfer_id',
            'rejection_reason',
            'requested_at',
            'processed_at',
            'processed_by'
        ]

    def get_coach(self, obj):
        coach = obj.coach
        user = coach.user
        profile = getattr(user, 'profile', None)
        coach_name = coach.name or (profile.full_name if profile else "") or user.email
        return {
            "id": str(coach.id),
            "user_id": str(user.id),
            "name": coach_name,
            "email": user.email,
            "rating": str(coach.rating),
            "verified": coach.verified
        }

    def get_processed_by(self, obj):
        if obj.processed_by:
            return {
                "id": str(obj.processed_by.id),
                "email": obj.processed_by.email
            }
        return None


class DashboardPayoutDetailSerializer(serializers.Serializer):
    id = serializers.UUIDField(read_only=True)
    amount = serializers.CharField(read_only=True)
    currency = serializers.CharField(read_only=True)
    status = serializers.CharField(read_only=True)
    stripe_transfer_id = serializers.CharField(read_only=True, allow_null=True)
    rejection_reason = serializers.CharField(read_only=True, allow_null=True)
    requested_at = serializers.DateTimeField(read_only=True)
    processed_at = serializers.DateTimeField(read_only=True, allow_null=True)
    processed_by_email = serializers.CharField(read_only=True, allow_null=True)
    coach = serializers.DictField(read_only=True)
    stripe_account = serializers.DictField(read_only=True, allow_null=True)
    wallet = serializers.DictField(read_only=True, allow_null=True)
    recent_transactions = serializers.ListField(read_only=True)


class DashboardPayoutRejectSerializer(serializers.Serializer):
    rejection_reason = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        help_text="Reason for rejecting the payout request."
    )


class DashboardWalletTransactionSerializer(serializers.ModelSerializer):
    wallet_id = serializers.UUIDField(source='wallet.id', read_only=True)
    coach = serializers.SerializerMethodField()
    booking = serializers.SerializerMethodField()
    payout_request = serializers.SerializerMethodField()
    transaction_type_display = serializers.CharField(source='get_transaction_type_display', read_only=True)

    class Meta:
        model = WalletTransaction
        fields = [
            'id',
            'wallet_id',
            'coach',
            'booking',
            'payout_request',
            'transaction_type',
            'transaction_type_display',
            'gross_amount',
            'commission_rate',
            'commission_amount',
            'amount',
            'description',
            'created_at'
        ]
        read_only_fields = fields

    def get_coach(self, obj):
        wallet = obj.wallet
        if not wallet or not wallet.coach:
            return None
        coach = wallet.coach
        user = coach.user
        profile = getattr(user, 'profile', None)
        coach_name = coach.name or (profile.full_name if profile else "") or user.email
        coach_avatar = coach.avatar or (profile.avatar if profile else None)
        avatar_url = build_absolute_avatar_url(coach_avatar, self.context) if coach_avatar else None

        return {
            "id": str(coach.id),
            "user_id": str(user.id),
            "name": coach_name,
            "email": user.email,
            "avatar": avatar_url,
            "rating": str(coach.rating),
            "verified": coach.verified
        }

    def get_booking(self, obj):
        booking = obj.booking
        if not booking:
            return None

        client_user = booking.user
        client_profile = getattr(client_user, 'profile', None) if client_user else None
        client_name = client_profile.full_name if client_profile else (client_user.email if client_user else "")

        return {
            "id": str(booking.id),
            "service_title": booking.service.title if booking.service else None,
            "client_name": client_name,
            "client_email": client_user.email if client_user else None,
            "status": booking.status
        }

    def get_payout_request(self, obj):
        payout = obj.payout_request
        if not payout:
            return None

        return {
            "id": str(payout.id),
            "amount": f"{payout.amount:.2f}",
            "currency": payout.currency,
            "status": payout.status,
            "stripe_transfer_id": payout.stripe_transfer_id
        }


class DashboardPaymentSerializer(serializers.ModelSerializer):
    user = serializers.SerializerMethodField()
    coach = serializers.SerializerMethodField()
    booking = serializers.SerializerMethodField()

    class Meta:
        model = ServicePayment
        fields = [
            'id',
            'user',
            'coach',
            'booking',
            'amount',
            'commission_rate',
            'platform_fee',
            'net_amount',
            'currency',
            'payment_method',
            'transaction_id',
            'status',
            'paid_at',
            'created_at'
        ]
        read_only_fields = fields

    def get_user(self, obj):
        user = obj.user
        if not user:
            return None
        profile = getattr(user, 'profile', None)
        full_name = profile.full_name if profile else user.email
        avatar_url = build_absolute_avatar_url(profile.avatar, self.context) if profile and profile.avatar else None

        return {
            "id": str(user.id),
            "email": user.email,
            "full_name": full_name,
            "avatar": avatar_url
        }

    def get_coach(self, obj):
        coach = obj.coach
        if not coach:
            return None
        user = coach.user
        profile = getattr(user, 'profile', None)
        coach_name = coach.name or (profile.full_name if profile else "") or user.email
        coach_avatar = coach.avatar or (profile.avatar if profile else None)
        avatar_url = build_absolute_avatar_url(coach_avatar, self.context) if coach_avatar else None

        return {
            "id": str(coach.id),
            "user_id": str(user.id),
            "name": coach_name,
            "email": user.email,
            "avatar": avatar_url,
            "rating": str(coach.rating),
            "verified": coach.verified
        }

    def get_booking(self, obj):
        booking = obj.booking
        if not booking:
            return None

        service = booking.service
        schedule = booking.schedule
        return {
            "id": str(booking.id),
            "service_title": service.title if service else None,
            "duration": service.duration if service else None,
            "status": booking.status,
            "start_time": schedule.start_time if schedule else None,
            "end_time": schedule.end_time if schedule else None
        }


class DashboardPaymentStatusUpdateSerializer(serializers.Serializer):
    status = serializers.CharField(required=True, help_text="New status for the service payment.")

    def validate_status(self, value):
        normalized = value.strip().upper()
        valid_choices = [c[0] for c in ServicePayment.ServicePaymentChoice.choices]
        if normalized not in valid_choices:
            raise serializers.ValidationError(
                f"Invalid status '{value}'. Must be one of {valid_choices}."
            )
        return normalized


class BiddingSlotSerializer(serializers.ModelSerializer):
    winning_coach = serializers.SerializerMethodField()
    winning_ticket_number = serializers.SerializerMethodField()
    current_top_bid = serializers.SerializerMethodField()
    total_bids_count = serializers.SerializerMethodField()
    total_tickets_count = serializers.SerializerMethodField()

    class Meta:
        model = BiddingSlot
        fields = [
            'id',
            'slot_number',
            'slot_type',
            'minimum_price',
            'winning_coach',
            'winning_bid_amount',
            'winning_ticket_number',
            'current_top_bid',
            'total_bids_count',
            'total_tickets_count',
            'created_at'
        ]

    def get_winning_coach(self, obj):
        if not obj.winning_coach:
            return None
        coach = obj.winning_coach
        user = coach.user if hasattr(coach, 'user') else None
        profile = getattr(user, 'profile', None) if user else None
        coach_avatar = coach.avatar or (profile.avatar if profile else None)
        avatar_url = build_absolute_avatar_url(coach_avatar, self.context) if coach_avatar else None
        return {
            "id": str(coach.id),
            "user_id": str(user.id) if user else None,
            "name": coach.name or (profile.full_name if profile else "Coach"),
            "email": user.email if user else None,
            "avatar": avatar_url,
            "rating": f"{coach.rating:.2f}" if coach.rating is not None else "0.00",
            "verified": coach.verified
        }

    def get_winning_ticket_number(self, obj):
        if obj.winning_ticket:
            return obj.winning_ticket.ticket_number
        return None

    def get_current_top_bid(self, obj):
        if obj.slot_type == BiddingSlot.SlotType.BIDDING:
            top_bid = obj.bids.filter(status__in=[CoachBid.BidStatus.ACTIVE, CoachBid.BidStatus.OUTBID]).order_by('-amount', 'updated_at').first()
            return f"{top_bid.amount:.2f}" if top_bid else None
        return None

    def get_total_bids_count(self, obj):
        if obj.slot_type == BiddingSlot.SlotType.BIDDING:
            return obj.bids.count()
        elif obj.slot_type == BiddingSlot.SlotType.LOTTERY or obj.slot_number == 5:
            return obj.bidding_session.lottery_tickets.count()
        return 0

    def get_total_tickets_count(self, obj):
        if obj.slot_type == BiddingSlot.SlotType.LOTTERY or obj.slot_number == 5:
            return obj.bidding_session.lottery_tickets.count()
        return 0


class BiddingSessionListSerializer(serializers.ModelSerializer):
    total_bids_count = serializers.SerializerMethodField()
    total_tickets_sold = serializers.SerializerMethodField()
    slots_summary = serializers.SerializerMethodField()
    created_by_email = serializers.SerializerMethodField()

    class Meta:
        model = BiddingSession
        fields = [
            'id',
            'title',
            'status',
            'slot_1_min_price',
            'slot_2_min_price',
            'slot_3_min_price',
            'slot_4_min_price',
            'ticket_price',
            'bidding_start_date',
            'bidding_end_date',
            'featured_start_date',
            'featured_end_date',
            'is_finalized',
            'finalized_at',
            'auto_generated',
            'cycle_duration_minutes',
            'total_bids_count',
            'total_tickets_sold',
            'slots_summary',
            'created_by_email',
            'created_at'
        ]

    def get_total_bids_count(self, obj):
        return obj.bids.count()

    def get_total_tickets_sold(self, obj):
        return obj.lottery_tickets.count()

    def get_slots_summary(self, obj):
        slots = obj.slots.all().order_by('slot_number')
        return [
            {
                "slot_number": s.slot_number,
                "slot_type": s.slot_type,
                "minimum_price": f"{s.minimum_price:.2f}",
                "winning_coach_name": s.winning_coach.name if s.winning_coach else None,
                "winning_bid_amount": f"{s.winning_bid_amount:.2f}" if s.winning_bid_amount else None
            }
            for s in slots
        ]

    def get_created_by_email(self, obj):
        return obj.created_by.email if obj.created_by else None


class BiddingSessionDetailSerializer(serializers.ModelSerializer):
    slots = BiddingSlotSerializer(many=True, read_only=True)
    total_bids_count = serializers.SerializerMethodField()
    total_tickets_sold = serializers.SerializerMethodField()
    created_by_email = serializers.SerializerMethodField()

    class Meta:
        model = BiddingSession
        fields = [
            'id',
            'title',
            'status',
            'slot_1_min_price',
            'slot_2_min_price',
            'slot_3_min_price',
            'slot_4_min_price',
            'ticket_price',
            'bidding_start_date',
            'bidding_end_date',
            'featured_start_date',
            'featured_end_date',
            'is_finalized',
            'finalized_at',
            'auto_generated',
            'cycle_duration_minutes',
            'total_bids_count',
            'total_tickets_sold',
            'created_by_email',
            'slots',
            'created_at',
            'updated_at'
        ]

    def get_total_bids_count(self, obj):
        return obj.bids.count()

    def get_total_tickets_sold(self, obj):
        return obj.lottery_tickets.count()

    def get_created_by_email(self, obj):
        return obj.created_by.email if obj.created_by else None


class BiddingSessionCreateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=255, required=False, default="Featured Slots Bidding")
    slot_1_min_price = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal('0.00'))
    slot_2_min_price = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal('0.00'))
    slot_3_min_price = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal('0.00'))
    slot_4_min_price = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal('0.00'))
    ticket_price = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal('0.00'))
    bidding_start_date = serializers.DateTimeField()
    bidding_end_date = serializers.DateTimeField()
    featured_start_date = serializers.DateTimeField()
    featured_end_date = serializers.DateTimeField()
    auto_renew = serializers.BooleanField(required=False, default=True)
    cycle_duration_minutes = serializers.IntegerField(min_value=1, required=False)
    featured_duration_minutes = serializers.IntegerField(min_value=1, required=False)


class BiddingSessionUpdateSerializer(serializers.ModelSerializer):
    title = serializers.CharField(max_length=255, required=False)
    status = serializers.ChoiceField(choices=BiddingSession.SessionStatus.choices, required=False)
    slot_1_min_price = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal('0.00'), required=False)
    slot_2_min_price = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal('0.00'), required=False)
    slot_3_min_price = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal('0.00'), required=False)
    slot_4_min_price = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal('0.00'), required=False)
    ticket_price = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal('0.00'), required=False)
    bidding_start_date = serializers.DateTimeField(required=False)
    bidding_end_date = serializers.DateTimeField(required=False)
    featured_start_date = serializers.DateTimeField(required=False)
    featured_end_date = serializers.DateTimeField(required=False)
    auto_renew = serializers.BooleanField(required=False)
    cycle_duration_minutes = serializers.IntegerField(min_value=1, required=False)
    featured_duration_minutes = serializers.IntegerField(min_value=1, required=False)

    class Meta:
        model = BiddingSession
        fields = [
            'title',
            'status',
            'slot_1_min_price',
            'slot_2_min_price',
            'slot_3_min_price',
            'slot_4_min_price',
            'ticket_price',
            'bidding_start_date',
            'bidding_end_date',
            'featured_start_date',
            'featured_end_date',
            'auto_renew',
            'cycle_duration_minutes',
            'featured_duration_minutes',
        ]


class BiddingAutomationConfigSerializer(serializers.Serializer):
    is_enabled = serializers.BooleanField(required=False)
    auto_renew = serializers.BooleanField(required=False)
    title = serializers.CharField(max_length=255, required=False)
    cycle_duration_minutes = serializers.IntegerField(min_value=1, required=False)
    featured_duration_minutes = serializers.IntegerField(min_value=1, required=False)
    slot_1_min_price = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal('0.00'), required=False)
    slot_2_min_price = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal('0.00'), required=False)
    slot_3_min_price = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal('0.00'), required=False)
    slot_4_min_price = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal('0.00'), required=False)
    ticket_price = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal('0.00'), required=False)
    apply_to_active_session = serializers.BooleanField(required=False, default=True)


class BiddingSystemToggleSerializer(serializers.Serializer):
    is_enabled = serializers.BooleanField()


class DashboardSummaryCardsSerializer(serializers.Serializer):
    total_users = serializers.IntegerField()
    active_coaches = serializers.IntegerField()
    total_revenue = serializers.FloatField()
    new_signups_today = serializers.IntegerField()
    bookings_today = serializers.IntegerField()
    instant_texts = serializers.IntegerField()
    instant_calls = serializers.IntegerField()
    pending_reports = serializers.IntegerField()


class DashboardRecentActivityItemSerializer(serializers.Serializer):
    id = serializers.CharField()
    user_name = serializers.CharField()
    user_avatar = serializers.SerializerMethodField()
    action = serializers.CharField()
    type = serializers.CharField()
    created_at = serializers.DateTimeField()
    time_ago = serializers.CharField()

    def get_user_avatar(self, obj):
        avatar = obj.get('user_avatar') if isinstance(obj, dict) else getattr(obj, 'user_avatar', None)
        return build_absolute_avatar_url(avatar, self.context)


class DashboardFeaturedCoachBiddingItemSerializer(serializers.Serializer):
    rank = serializers.IntegerField()
    slot_number = serializers.IntegerField()
    type = serializers.CharField()
    coach_id = serializers.CharField(allow_null=True, required=False)
    coach_name = serializers.CharField()
    coach_avatar = serializers.SerializerMethodField()
    current_winning_bid = serializers.FloatField()
    is_raffle_winner = serializers.BooleanField()
    display_text = serializers.CharField()

    def get_coach_avatar(self, obj):
        avatar = obj.get('coach_avatar') if isinstance(obj, dict) else getattr(obj, 'coach_avatar', None)
        return build_absolute_avatar_url(avatar, self.context)


class DashboardPendingCoachItemSerializer(serializers.Serializer):
    id = serializers.CharField(allow_null=True, required=False)
    name = serializers.CharField()
    email = serializers.EmailField(allow_null=True, required=False)
    avatar = serializers.SerializerMethodField()
    status = serializers.CharField()
    specialty = serializers.CharField()
    experience = serializers.CharField()
    subtitle = serializers.CharField()
    created_at = serializers.DateTimeField()

    def get_avatar(self, obj):
        avatar = obj.get('avatar') if isinstance(obj, dict) else getattr(obj, 'avatar', None)
        return build_absolute_avatar_url(avatar, self.context)


class DashboardCoachApprovalSerializer(serializers.Serializer):
    total_pending_count = serializers.IntegerField()
    coaches = DashboardPendingCoachItemSerializer(many=True)


class DashboardRevenueChartPointSerializer(serializers.Serializer):
    month = serializers.CharField()
    year = serializers.IntegerField()
    revenue = serializers.FloatField()


class DashboardRevenueThisMonthSerializer(serializers.Serializer):
    monthly_revenue = serializers.FloatField()
    platform_fees = serializers.FloatField()
    platform_fee_percentage = serializers.FloatField()
    net_earnings = serializers.FloatField()


class DashboardRevenueOverviewSerializer(serializers.Serializer):
    chart_data = DashboardRevenueChartPointSerializer(many=True)
    this_month = DashboardRevenueThisMonthSerializer()


class DashboardOverviewResponseSerializer(serializers.Serializer):
    summary_cards = DashboardSummaryCardsSerializer()
    recent_activity = DashboardRecentActivityItemSerializer(many=True)
    featured_coaches_bidding = DashboardFeaturedCoachBiddingItemSerializer(many=True)
    coach_approval = DashboardCoachApprovalSerializer()
    revenue_overview = DashboardRevenueOverviewSerializer()


class DashboardFinancialStatsSerializer(serializers.Serializer):
    total_payment_today = serializers.DecimalField(max_digits=12, decimal_places=2)
    platform_earnings_today = serializers.DecimalField(max_digits=12, decimal_places=2)
    total_pending_payouts_amount = serializers.DecimalField(max_digits=12, decimal_places=2)
    # TODO: open_disputes_count is currently filled with dummy data (0) because
    # dispute models and Stripe dispute webhooks are not yet implemented.
    open_disputes_count = serializers.IntegerField(
        help_text="Count of open payment/session disputes. Currently returns placeholder value 0."
    )


class DashboardSendMessageSerializer(serializers.Serializer):
    """
    Serializer for admin dashboard send message endpoint.
    Accepts recipient user_type ('user' or 'coach'), id, message_title, message_body, and optional attachment.
    """
    user_type = serializers.CharField(
        help_text="Recipient type: 'user' or 'coach'."
    )
    id = serializers.UUIDField(
        help_text="Target recipient ID (User ID for 'user', or CoachProfile ID / User ID for 'coach')."
    )
    message_title = serializers.CharField(
        max_length=255,
        help_text="Subject or title of the message."
    )
    message_body = serializers.CharField(
        help_text="Content or body of the message."
    )
    attachment = serializers.FileField(
        required=False,
        allow_null=True,
        default=None,
        help_text="Optional file attachment."
    )

    def to_internal_value(self, data):
        mutable_data = data.copy() if hasattr(data, 'copy') else dict(data)
        if 'title' in mutable_data and 'message_title' not in mutable_data:
            mutable_data['message_title'] = mutable_data['title']
        if 'body' in mutable_data and 'message_body' not in mutable_data:
            mutable_data['message_body'] = mutable_data['body']
        if 'user_id' in mutable_data and 'id' not in mutable_data:
            mutable_data['id'] = mutable_data['user_id']
        if 'user_type' in mutable_data and isinstance(mutable_data['user_type'], str):
            mutable_data['user_type'] = mutable_data['user_type'].strip().lower()
        return super().to_internal_value(mutable_data)

    def validate_user_type(self, value):
        val = str(value).strip().lower()
        if val not in ['user', 'coach']:
            raise serializers.ValidationError("user_type must be either 'user' or 'coach'.")
        return val


class DashboardSendMessageResponseSerializer(serializers.Serializer):
    """
    Serializer for the response of admin dashboard send message endpoint.
    """
    message = serializers.CharField()
    recipient_email = serializers.EmailField()
    recipient_name = serializers.CharField(allow_blank=True, allow_null=True)
    user_type = serializers.CharField()
    message_title = serializers.CharField()
    has_attachment = serializers.BooleanField()


class AdminNotificationSerializer(serializers.ModelSerializer):
    recipient_email = serializers.SerializerMethodField()

    class Meta:
        model = AdminNotification
        fields = [
            'id',
            'recipient',
            'recipient_email',
            'title',
            'message',
            'notification_type',
            'target_id',
            'metadata',
            'is_read',
            'read_at',
            'created_at',
            'updated_at',
        ]
        read_only_fields = fields

    def get_recipient_email(self, obj):
        return obj.recipient.email if obj.recipient else None


class AdminNotificationBulkMarkReadSerializer(serializers.Serializer):
    notification_ids = serializers.ListField(
        child=serializers.UUIDField(),
        required=False,
        allow_empty=True,
        help_text="Optional list of notification UUIDs to mark as read."
    )
    mark_all = serializers.BooleanField(
        required=False,
        default=False,
        help_text="If true, marks all unread notifications for this admin as read."
    )

    def validate(self, attrs):
        mark_all = attrs.get('mark_all', False)
        notification_ids = attrs.get('notification_ids', [])
        if not mark_all and not notification_ids:
            raise serializers.ValidationError(
                "Either mark_all must be true or notification_ids must contain at least one ID."
            )
        return attrs


class AdminNotificationBulkDeleteSerializer(serializers.Serializer):
    notification_ids = serializers.ListField(
        child=serializers.UUIDField(),
        allow_empty=False,
        help_text="List of notification UUIDs to delete."
    )


class DashboardDiscountUserSummarySerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ['id', 'email', 'role', 'full_name']

    def get_full_name(self, obj):
        if getattr(obj, 'role', '') == 'coach':
            coach_profile = getattr(obj, 'coach_profile', None)
            if coach_profile and coach_profile.name:
                return coach_profile.name
        profile = getattr(obj, 'profile', None)
        if profile and profile.full_name:
            return profile.full_name
        return getattr(obj, 'username', '') or getattr(obj, 'email', '')


class DashboardDiscountPlanSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = Plan
        fields = ['id', 'name', 'price', 'type', 'billing_cycle']


class DashboardDiscountListSerializer(serializers.ModelSerializer):
    applicable_plans = DashboardDiscountPlanSummarySerializer(many=True, read_only=True)
    assigned_users = DashboardDiscountUserSummarySerializer(many=True, read_only=True)
    assigned_users_count = serializers.SerializerMethodField()
    applicable_plans_count = serializers.SerializerMethodField()

    class Meta:
        model = Discount
        fields = [
            'id',
            'name',
            'code',
            'discount_type',
            'discount_value',
            'applicable_plans',
            'applicable_plans_count',
            'assigned_users',
            'assigned_users_count',
            'start_date',
            'end_date',
            'max_uses',
            'max_uses_per_user',
            'used_count',
            'is_active',
            'created_at',
            'updated_at',
        ]

    def get_assigned_users_count(self, obj):
        return obj.assigned_users.count()

    def get_applicable_plans_count(self, obj):
        return obj.applicable_plans.count()


class DashboardDiscountCreateUpdateSerializer(serializers.ModelSerializer):
    applicable_plan_ids = serializers.ListField(
        child=serializers.UUIDField(),
        required=False,
        allow_empty=True,
        write_only=True,
        help_text="List of Plan UUIDs that this discount applies to."
    )
    assigned_user_ids = serializers.ListField(
        child=serializers.UUIDField(),
        required=False,
        allow_empty=True,
        write_only=True,
        help_text="List of User/Coach UUIDs assigned to this discount."
    )
    discount_value = serializers.DecimalField(
        max_digits=10,
        decimal_places=2,
        required=False,
        default=Decimal('0.00')
    )

    class Meta:
        model = Discount
        fields = [
            'id',
            'name',
            'code',
            'discount_type',
            'discount_value',
            'applicable_plan_ids',
            'assigned_user_ids',
            'start_date',
            'end_date',
            'max_uses',
            'max_uses_per_user',
            'is_active',
        ]

    def validate_code(self, value):
        if not value:
            return None
        code_clean = value.strip().upper()
        qs = Discount.objects.filter(code__iexact=code_clean)
        if self.instance:
            qs = qs.exclude(id=self.instance.id)
        if qs.exists():
            raise serializers.ValidationError(f"Discount code '{code_clean}' is already in use.")
        return code_clean

    def validate(self, attrs):
        discount_type = attrs.get('discount_type') or (self.instance.discount_type if self.instance else None)
        discount_value = attrs.get('discount_value', self.instance.discount_value if self.instance else Decimal('0.00'))

        if discount_type == Discount.DiscountType.FREE:
            attrs['discount_value'] = Decimal('0.00')
        elif discount_type == Discount.DiscountType.PERCENTAGE:
            if discount_value is None or discount_value <= Decimal('0.00') or discount_value > Decimal('100.00'):
                raise serializers.ValidationError({
                    "discount_value": "Percentage discount must be greater than 0% and at most 100%."
                })
        elif discount_type == Discount.DiscountType.AMOUNT:
            if discount_value is None or discount_value <= Decimal('0.00'):
                raise serializers.ValidationError({
                    "discount_value": "Amount discount must be greater than 0.00."
                })

        start_date = attrs.get('start_date', self.instance.start_date if self.instance else None)
        end_date = attrs.get('end_date', self.instance.end_date if self.instance else None)
        if start_date and end_date and end_date < start_date:
            raise serializers.ValidationError({
                "end_date": "End date must be greater than or equal to start date."
            })

        # Validate plan IDs
        plan_ids = attrs.get('applicable_plan_ids')
        if plan_ids is not None:
            existing_plans = set(Plan.objects.filter(id__in=plan_ids).values_list('id', flat=True))
            missing_plans = [str(pid) for pid in plan_ids if pid not in existing_plans]
            if missing_plans:
                raise serializers.ValidationError({
                    "applicable_plan_ids": f"Plans not found: {', '.join(missing_plans)}"
                })

        # Validate user IDs
        user_ids = attrs.get('assigned_user_ids')
        if user_ids is not None:
            existing_users = set(User.objects.filter(id__in=user_ids).values_list('id', flat=True))
            missing_users = [str(uid) for uid in user_ids if uid not in existing_users]
            if missing_users:
                raise serializers.ValidationError({
                    "assigned_user_ids": f"Users/Coaches not found: {', '.join(missing_users)}"
                })

        return attrs

    def create(self, validated_data):
        plan_ids = validated_data.pop('applicable_plan_ids', [])
        user_ids = validated_data.pop('assigned_user_ids', [])
        request = self.context.get('request')
        validated_data['created_by'] = getattr(request, 'user', None)

        discount = Discount.objects.create(**validated_data)
        if plan_ids:
            discount.applicable_plans.set(plan_ids)
        if user_ids:
            discount.assigned_users.set(user_ids)
        return discount

    def update(self, instance, validated_data):
        plan_ids = validated_data.pop('applicable_plan_ids', None)
        user_ids = validated_data.pop('assigned_user_ids', None)

        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()

        if plan_ids is not None:
            instance.applicable_plans.set(plan_ids)
        if user_ids is not None:
            instance.assigned_users.set(user_ids)

        return instance


class DashboardCreditPackSerializer(serializers.ModelSerializer):
    """Serializer for admin CRUD management of coach cold-message credit packs."""

    class Meta:
        from apps.coaches.models import CreditPack

        model = CreditPack
        fields = [
            'id',
            'slug',
            'name',
            'credits',
            'price',
            'currency',
            'is_active',
            'sort_order',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def validate_credits(self, value):
        if value is None or value < 1:
            raise serializers.ValidationError("Credits must be at least 1.")
        return value

    def validate_price(self, value):
        if value is None or value <= Decimal('0.00'):
            raise serializers.ValidationError("Price must be greater than 0.00.")
        return value

    def validate_currency(self, value):
        cleaned = (value or 'USD').strip().upper()
        if not cleaned:
            return 'USD'
        return cleaned

    def validate_slug(self, value):
        if not value:
            return None
        from django.utils.text import slugify
        from apps.coaches.models import CreditPack

        cleaned = slugify(value)[:50]
        if not cleaned:
            return None
        qs = CreditPack.objects.filter(slug__iexact=cleaned)
        if self.instance:
            qs = qs.exclude(id=self.instance.id)
        if qs.exists():
            raise serializers.ValidationError(f"Slug '{cleaned}' is already in use.")
        return cleaned

    def create(self, validated_data):
        from django.utils.text import slugify
        from apps.coaches.models import CreditPack
        import uuid as _uuid

        if not validated_data.get('slug'):
            base = slugify(validated_data.get('name', 'pack'))[:40] or 'pack'
            candidate = base
            if CreditPack.objects.filter(slug=candidate).exists():
                candidate = f"{base[:34]}-{_uuid.uuid4().hex[:6]}"
            validated_data['slug'] = candidate
        return super().create(validated_data)














