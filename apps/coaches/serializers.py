from decimal import Decimal
from rest_framework import serializers
from django.shortcuts import get_object_or_404
from django.db import transaction
from django.db.models import Avg, Count
from .models import (
    CoachProfile,
    CoachCertification,
    Availability,
    Unavailability,
    Service,
    BookingRescheduleRequest,
    CoachReview,
    CoachWallet,
    PayoutRequest,
    WalletTransaction,
    CoachFollowUp,
    FollowUpFrequency
)
from .enums import Specialty, CoachingStyle
from apps.accounts.utils import build_absolute_avatar_url, AbsoluteAvatarField

class CoachCertificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = CoachCertification
        fields = ['id', 'file', 'name', 'created_at']
        read_only_fields = ['id', 'created_at']


class AvailabilitySerializer(serializers.ModelSerializer):
    class Meta:
        model = Availability
        fields = ['id', 'day_of_week', 'start_time', 'end_time']
        read_only_fields = ['id']

    def validate_day_of_week(self, value):
        valid_days = ['MONDAY', 'TUESDAY', 'WEDNESDAY', 'THURSDAY', 'FRIDAY', 'SATURDAY', 'SUNDAY']
        value_upper = value.upper()
        if value_upper not in valid_days:
            raise serializers.ValidationError(f"Invalid day of week. Must be one of: {', '.join(valid_days)}")
        return value_upper

    def validate(self, attrs):
        start_time = attrs.get('start_time')
        end_time = attrs.get('end_time')
        if start_time and end_time and start_time >= end_time:
            raise serializers.ValidationError("Start time must be before end time.")
        return attrs


class UnavailabilitySerializer(serializers.ModelSerializer):
    class Meta:
        model = Unavailability
        fields = ['id', 'start_date', 'end_date', 'start_time', 'end_time']
        read_only_fields = ['id']

    def validate(self, data):
        start_date = data.get('start_date')
        end_date = data.get('end_date')
        start_time = data.get('start_time')
        end_time = data.get('end_time')

        if start_date and end_date:
            if start_date > end_date:
                raise serializers.ValidationError("Start date must be before or equal to end date.")
            if start_date == end_date and start_time and end_time and start_time >= end_time:
                raise serializers.ValidationError("Start time must be before end time for the same day.")
        return data


class ServiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Service
        fields = ['id', 'title', 'description', 'duration', 'price', 'is_active', 'created_at']
        read_only_fields = ['id', 'created_at']


class CoachProfileSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(source='user.id', read_only=True)
    avatar = AbsoluteAvatarField(required=False, allow_null=True)
    stripe_connected = serializers.SerializerMethodField()
    certifications = CoachCertificationSerializer(many=True, read_only=True)
    availabilities = AvailabilitySerializer(many=True, read_only=True)
    unavailabilities = UnavailabilitySerializer(many=True, read_only=True)
    services = ServiceSerializer(many=True, read_only=True)

    class Meta:
        model = CoachProfile
        fields = [
            'id', 'name', 'location', 'description', 'rating', 'total_reviews', 'verified',
            'specialties', 'coaching_styles', 'years_of_experience', 'expertise_level', 'elevator_pitch', 'bio',
            'per_minute_rate', 'is_per_minute_active', 'per_text_rate', 'is_per_text_active',
            'cancellation_policy', 'cancellation_prior',
            'profile_completed', 'avatar', 'stripe_connected', 'certifications', 'availabilities', 'unavailabilities', 'services'
        ]
        read_only_fields = [
            'id', 'rating', 'total_reviews', 'verified', 'stripe_connected',
            'certifications', 'availabilities', 'unavailabilities', 'services'
        ]

    def get_stripe_connected(self, obj):
        return hasattr(obj, 'stripe_account') and obj.stripe_account.details_submitted

    def to_internal_value(self, data):
        if hasattr(data, 'getlist'):
            mutable = data.dict()
            for field in ('specialties', 'coaching_styles'):
                if field in data:
                    values = [v for v in data.getlist(field) if v != '']
                    if len(values) == 1 and values[0].startswith('['):
                        try:
                            import json
                            parsed = json.loads(values[0])
                            if isinstance(parsed, list):
                                values = parsed
                        except Exception:
                            pass
                    mutable[field] = values
            data = mutable
        return super().to_internal_value(data)

    def validate_specialties(self, value):
        if not isinstance(value, list):
            raise serializers.ValidationError("Specialties must be a list of strings.")
        from .models import ExpertiseArea
        valid_specialties = set(ExpertiseArea.objects.values_list('name', flat=True))
        for val in value:
            if val not in valid_specialties:
                raise serializers.ValidationError(f"'{val}' is not a valid specialty. Valid options are: {list(valid_specialties)}")
        return value

    def validate_coaching_styles(self, value):
        if not isinstance(value, list):
            raise serializers.ValidationError("Coaching styles must be a list of strings.")
        from .models import CoachingStyleOption
        valid_styles = set(CoachingStyleOption.objects.values_list('name', flat=True))
        for val in value:
            if val not in valid_styles:
                raise serializers.ValidationError(f"'{val}' is not a valid coaching style. Valid options are: {list(valid_styles)}")
        return value

    def validate_expertise_level(self, value):
        if value:
            from .models import ExpertiseLevel
            valid_levels = set(ExpertiseLevel.objects.values_list('name', flat=True))  # type: ignore[attr-defined]
            if value not in valid_levels:
                raise serializers.ValidationError(f"'{value}' is not a valid expertise level. Valid options are: {list(valid_levels)}")
        return value

class SimpleCoachProfileSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(source='user.id', read_only=True)
    avatar = AbsoluteAvatarField(required=False, allow_null=True)
    has_booked_before = serializers.SerializerMethodField()

    class Meta:
        model = CoachProfile
        fields = ['id', 'name', 'location', 'avatar', 'description', 'rating', 'total_reviews', 'verified', 'has_booked_before']
        read_only_fields = ['id', 'rating', 'total_reviews', 'verified', 'has_booked_before']

    def get_has_booked_before(self, obj) -> bool:
        if hasattr(obj, 'has_booked_before'):
            return bool(obj.has_booked_before)

        request = self.context.get('request')
        if not request or not getattr(request, 'user', None) or not request.user.is_authenticated:
            return False

        if not hasattr(request, '_booked_coach_ids'):
            from apps.coaches.models import BookingSession
            request._booked_coach_ids = set(
                BookingSession.objects.filter(user=request.user).values_list('coach_id', flat=True)
            )

        return obj.id in request._booked_coach_ids


class CoachReviewSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source='user.profile.full_name', read_only=True)
    user_avatar = serializers.SerializerMethodField()

    class Meta:
        model = CoachReview
        fields = ['id', 'rating', 'review', 'user_name', 'user_avatar', 'created_at']
        read_only_fields = ['id', 'created_at']

    def get_user_avatar(self, obj):
        profile = getattr(obj.user, 'profile', None) if obj.user else None
        if profile and profile.avatar:
            return build_absolute_avatar_url(profile.avatar, self.context)
        return None

    def validate_rating(self, value):
        if value < 1 or value > 5:
            raise serializers.ValidationError("Rating must be between 1 and 5.")
        return value

    def validate(self, data):
        request = self.context.get('request')
        if not request or not request.user:
            raise serializers.ValidationError("Authentication credentials were not provided.")

        if request.user.role != 'user':
            raise serializers.ValidationError("Only users with role 'user' can review coaches.")

        view = self.context.get('view')
        if view is None:
            raise serializers.ValidationError("View context was not provided.")
        coach_user_id = view.kwargs.get('id')
        coach_profile = get_object_or_404(CoachProfile, user_id=coach_user_id)

        if coach_profile.user == request.user:
            raise serializers.ValidationError("You cannot review yourself.")

        if CoachReview.objects.filter(coach=coach_profile, user=request.user).exists():
            raise serializers.ValidationError("You have already reviewed this coach.")

        return data

    def create(self, validated_data):
        request = self.context.get('request')
        if not request or not request.user:
            raise serializers.ValidationError("Authentication credentials were not provided.")
        view = self.context.get('view')
        if view is None:
            raise serializers.ValidationError("View context was not provided.")
        coach_user_id = view.kwargs.get('id')

        from .services import coaches as coach_service
        return coach_service.create_coach_review(
            user=request.user,
            coach_user_id=coach_user_id,
            rating=validated_data['rating'],
            review_text=validated_data.get('review', '')
        )


class CoachingStyleOptionSerializer(serializers.ModelSerializer):
    class Meta:
        from .models import CoachingStyleOption
        model = CoachingStyleOption
        fields = ['id', 'name', 'created_at']
        read_only_fields = ['id', 'created_at']


class ExpertiseAreaSerializer(serializers.ModelSerializer):
    class Meta:
        from .models import ExpertiseArea
        model = ExpertiseArea
        fields = ['id', 'name', 'created_at']
        read_only_fields = ['id', 'created_at']


class ExpertiseLevelSerializer(serializers.ModelSerializer):
    class Meta:
        from .models import ExpertiseLevel
        model = ExpertiseLevel
        fields = ['id', 'name', 'created_at']
        read_only_fields = ['id', 'created_at']



class AvailableSlotsQuerySerializer(serializers.Serializer):
    service_id = serializers.UUIDField(required=True)
    date = serializers.DateField(required=True)

    def validate_date(self, value):
        from django.utils.timezone import now
        # Must be today or in the future
        if value < now().date():
            raise serializers.ValidationError("Date must be today or in the future.")
        return value


class AvailableSlotSerializer(serializers.Serializer):
    start_time = serializers.DateTimeField()
    end_time = serializers.DateTimeField()


class BookServiceSerializer(serializers.Serializer):
    service_id = serializers.UUIDField(required=True)
    date = serializers.DateField(required=True)
    start_time = serializers.TimeField(required=True)
    payment_mode = serializers.ChoiceField(
        choices=['checkout_session', 'payment_sheet'],
        default='checkout_session',
        required=False,
    )

    def validate_date(self, value):
        from django.utils.timezone import now
        if value < now().date():
            raise serializers.ValidationError("Booking date must be today or in the future.")
        return value


class ConfirmBookingPaymentSerializer(serializers.Serializer):
    booking_id = serializers.UUIDField(required=True)


class ConfirmBookingResponseSerializer(serializers.Serializer):
    booking_id = serializers.UUIDField(read_only=True)
    status = serializers.CharField(max_length=50, read_only=True)
    payment_status = serializers.CharField(max_length=50, read_only=True)


class BookingReceiptSerializer(serializers.Serializer):
    booking_id = serializers.UUIDField(read_only=True)
    amount = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)
    currency = serializers.CharField(max_length=10, read_only=True)
    payment_status = serializers.CharField(max_length=50, read_only=True)
    payment_link = serializers.CharField(max_length=500, read_only=True)


class BookingSessionSerializer(serializers.ModelSerializer):
    user_id = serializers.CharField(source='user.id', read_only=True)
    service_id = serializers.CharField(source='service.id', read_only=True)
    title = serializers.CharField(source='schedule.title', read_only=True)
    start_time = serializers.DateTimeField(source='schedule.start_time', read_only=True)
    end_time = serializers.DateTimeField(source='schedule.end_time', read_only=True)
    duration = serializers.IntegerField(source='service.duration', read_only=True)
    client_name = serializers.SerializerMethodField()
    client_avatar = serializers.SerializerMethodField()
    price = serializers.DecimalField(source='service.price', max_digits=10, decimal_places=2, read_only=True)
    cancellation_prior = serializers.SerializerMethodField()
    cancellation_prior_hours = serializers.SerializerMethodField()
    can_cancel = serializers.SerializerMethodField()
    cancellation_reason = serializers.CharField(read_only=True, allow_null=True)
    cancelled_at = serializers.DateTimeField(read_only=True, allow_null=True)
    has_pending_reschedule = serializers.SerializerMethodField()
    pending_reschedule = serializers.SerializerMethodField()

    class Meta:
        from .models import BookingSession
        model = BookingSession
        fields = [
            'id',
            'user_id',
            'service_id',
            'title',
            'start_time',
            'end_time',
            'duration',
            'client_name',
            'client_avatar',
            'price',
            'status',
            'cancellation_prior',
            'cancellation_prior_hours',
            'can_cancel',
            'cancellation_reason',
            'cancelled_at',
            'has_pending_reschedule',
            'pending_reschedule',
        ]

    def get_client_name(self, obj):
        try:
            return obj.user.profile.full_name or obj.user.email
        except Exception:
            return obj.user.email

    def get_client_avatar(self, obj):
        try:
            profile = getattr(obj.user, 'profile', None)
            if not profile or not profile.avatar:
                return None
            return build_absolute_avatar_url(profile.avatar, self.context)
        except Exception:
            return None

    def get_cancellation_prior(self, obj):
        return obj.coach.cancellation_prior if obj.coach else None

    def get_cancellation_prior_hours(self, obj):
        from .services.bookings import parse_cancellation_prior_hours
        return parse_cancellation_prior_hours(obj.coach.cancellation_prior if obj.coach else None)

    def get_can_cancel(self, obj):
        from .services.bookings import check_session_cancellation
        can_cancel, _, _ = check_session_cancellation(obj)
        return can_cancel

    def get_has_pending_reschedule(self, obj):
        return obj.reschedule_requests.filter(status='PENDING').exists()

    def get_pending_reschedule(self, obj):
        req = obj.reschedule_requests.filter(status='PENDING').first()
        if not req:
            return None
        requested_by_role = 'coach' if obj.coach and req.requested_by_id == obj.coach.user_id else 'user'
        return {
            'id': str(req.id),
            'requested_by_id': str(req.requested_by_id) if req.requested_by_id else None,
            'requested_by_role': requested_by_role,
            'desired_start_time': req.desired_start_time.isoformat() if req.desired_start_time else None,
            'desired_end_time': req.desired_end_time.isoformat() if req.desired_end_time else None,
            'reason': req.reason,
            'created_at': req.created_at.isoformat() if req.created_at else None,
        }


class UserBookingSessionSerializer(serializers.ModelSerializer):
    title = serializers.CharField(source='schedule.title', read_only=True)
    start_time = serializers.DateTimeField(source='schedule.start_time', read_only=True)
    end_time = serializers.DateTimeField(source='schedule.end_time', read_only=True)
    duration = serializers.IntegerField(source='service.duration', read_only=True)
    price = serializers.DecimalField(source='service.price', max_digits=10, decimal_places=2, read_only=True)
    coach_id = serializers.UUIDField(source='coach.id', read_only=True)
    coach_name = serializers.SerializerMethodField()
    coach_avatar = serializers.SerializerMethodField()
    coach = serializers.SerializerMethodField()
    meeting_link = serializers.CharField(read_only=True, allow_null=True)
    cancellation_prior = serializers.SerializerMethodField()
    cancellation_prior_hours = serializers.SerializerMethodField()
    can_cancel = serializers.SerializerMethodField()
    cancellation_reason = serializers.CharField(read_only=True, allow_null=True)
    cancelled_at = serializers.DateTimeField(read_only=True, allow_null=True)
    has_pending_reschedule = serializers.SerializerMethodField()
    pending_reschedule = serializers.SerializerMethodField()

    class Meta:
        from .models import BookingSession
        model = BookingSession
        fields = [
            'id',
            'coach_id',
            'coach_name',
            'coach_avatar',
            'coach',
            'title',
            'start_time',
            'end_time',
            'duration',
            'price',
            'status',
            'meeting_link',
            'booked_at',
            'cancellation_prior',
            'cancellation_prior_hours',
            'can_cancel',
            'cancellation_reason',
            'cancelled_at',
            'has_pending_reschedule',
            'pending_reschedule',
        ]

    def get_coach_name(self, obj):
        if not obj.coach:
            return None
        return obj.coach.name or obj.coach.user.email

    def get_coach_avatar(self, obj):
        coach = obj.coach
        if not coach or not coach.avatar:
            return None
        return build_absolute_avatar_url(coach.avatar, self.context)

    def get_coach(self, obj):
        if not obj.coach:
            return None
        return {
            'id': str(obj.coach.id),
            'name': self.get_coach_name(obj),
            'avatar': self.get_coach_avatar(obj),
            'cancellation_prior': obj.coach.cancellation_prior,
        }

    def get_cancellation_prior(self, obj):
        return obj.coach.cancellation_prior if obj.coach else None

    def get_cancellation_prior_hours(self, obj):
        from .services.bookings import parse_cancellation_prior_hours
        return parse_cancellation_prior_hours(obj.coach.cancellation_prior if obj.coach else None)

    def get_can_cancel(self, obj):
        from .services.bookings import check_session_cancellation
        can_cancel, _, _ = check_session_cancellation(obj)
        return can_cancel

    def get_has_pending_reschedule(self, obj):
        return obj.reschedule_requests.filter(status='PENDING').exists()

    def get_pending_reschedule(self, obj):
        req = obj.reschedule_requests.filter(status='PENDING').first()
        if not req:
            return None
        requested_by_role = 'coach' if obj.coach and req.requested_by_id == obj.coach.user_id else 'user'
        return {
            'id': str(req.id),
            'requested_by_id': str(req.requested_by_id) if req.requested_by_id else None,
            'requested_by_role': requested_by_role,
            'desired_start_time': req.desired_start_time.isoformat() if req.desired_start_time else None,
            'desired_end_time': req.desired_end_time.isoformat() if req.desired_end_time else None,
            'reason': req.reason,
            'created_at': req.created_at.isoformat() if req.created_at else None,
        }


class CoachEarningStatsSerializer(serializers.Serializer):
    net_earning_this_month = serializers.FloatField(read_only=True)
    lifetime_earning = serializers.FloatField(read_only=True)
    average_rating = serializers.FloatField(read_only=True)
    total_rating = serializers.IntegerField(read_only=True)
    total_minutes_coached = serializers.IntegerField(read_only=True)


class MonthlyEarningQuerySerializer(serializers.Serializer):
    month = serializers.CharField(required=False, allow_blank=True)
    year = serializers.IntegerField(min_value=1900, max_value=2100, required=False, allow_null=True)
    selected_month = serializers.CharField(required=False, allow_blank=True)
    selected_year = serializers.IntegerField(min_value=1900, max_value=2100, required=False, allow_null=True)
    date = serializers.CharField(required=False, allow_blank=True)

    def validate(self, attrs):
        import calendar
        import re

        month_name_map = {name.lower(): i for i, name in enumerate(calendar.month_name) if name}
        month_abbr_map = {abbr.lower(): i for i, abbr in enumerate(calendar.month_abbr) if abbr}

        year_val = attrs.get('year') or attrs.get('selected_year')
        raw_month = attrs.get('month') if attrs.get('month') is not None else attrs.get('selected_month')
        raw_date = attrs.get('date')

        parsed_month = None

        if raw_date and str(raw_date).strip():
            date_str = str(raw_date).strip()
            match = re.match(r'^(\d{4})-(\d{1,2})(?:-\d{1,2})?$', date_str)
            if match:
                y = int(match.group(1))
                m = int(match.group(2))
                if 1 <= m <= 12 and 1900 <= y <= 2100:
                    parsed_month = m
                    year_val = year_val or y
                else:
                    raise serializers.ValidationError({"date": "Invalid month or year in date format (expected YYYY-MM or YYYY-MM-DD)."})
            else:
                raise serializers.ValidationError({"date": "Date must be in YYYY-MM or YYYY-MM-DD format."})

        if raw_month is not None and str(raw_month).strip():
            month_str = str(raw_month).strip()
            match_ym = re.match(r'^(\d{4})-(\d{1,2})$', month_str)
            if match_ym:
                y = int(match_ym.group(1))
                m = int(match_ym.group(2))
                if not (1 <= m <= 12):
                    raise serializers.ValidationError({"month": "Month must be between 1 and 12."})
                if not (1900 <= y <= 2100):
                    raise serializers.ValidationError({"year": "Year must be between 1900 and 2100."})
                parsed_month = m
                year_val = year_val or y
            elif month_str.isdigit():
                m = int(month_str)
                if not (1 <= m <= 12):
                    raise serializers.ValidationError({"month": "Month must be between 1 and 12."})
                parsed_month = m
            else:
                clean_name = month_str.lower()
                if clean_name in month_name_map:
                    parsed_month = month_name_map[clean_name]
                elif clean_name in month_abbr_map:
                    parsed_month = month_abbr_map[clean_name]
                else:
                    raise serializers.ValidationError({"month": "Invalid month. Provide an integer (1-12) or month name (e.g. 'April')."})

        attrs['month'] = parsed_month
        attrs['year'] = year_val
        return attrs


class CoachMonthlyEarningItemSerializer(serializers.Serializer):
    client_name = serializers.CharField(read_only=True)
    client_avatar = serializers.SerializerMethodField()
    session_date = serializers.CharField(read_only=True)
    session_time_window = serializers.CharField(read_only=True)
    duration_formatted = serializers.CharField(read_only=True)
    amount_formatted = serializers.CharField(read_only=True)
    amount = serializers.FloatField(read_only=True)

    def get_client_avatar(self, obj):
        avatar = obj.get('client_avatar') if isinstance(obj, dict) else getattr(obj, 'client_avatar', None)
        return build_absolute_avatar_url(avatar, self.context)


class CoachMonthlyEarningResponseSerializer(serializers.Serializer):
    month = serializers.IntegerField(read_only=True)
    month_name = serializers.CharField(read_only=True)
    year = serializers.IntegerField(read_only=True)
    total_earnings = serializers.FloatField(read_only=True, required=False)
    total_sessions = serializers.IntegerField(read_only=True, required=False)
    earnings = CoachMonthlyEarningItemSerializer(many=True, read_only=True)


class ConnectStripeRequestSerializer(serializers.Serializer):
    """No payload expected from frontend."""
    pass


class ConnectStripeResponseSerializer(serializers.Serializer):
    account_id = serializers.CharField(read_only=True)
    url = serializers.CharField(read_only=True)
    details_submitted = serializers.BooleanField(read_only=True)
    charges_enabled = serializers.BooleanField(read_only=True)
    payouts_enabled = serializers.BooleanField(read_only=True)
    status = serializers.CharField(read_only=True)
    created_at = serializers.DateTimeField(read_only=True)


class CoachStripeAccountDetailSerializer(serializers.Serializer):
    connected = serializers.BooleanField(read_only=True)
    account_id = serializers.CharField(read_only=True, required=False)
    account_type = serializers.CharField(read_only=True, required=False)
    country = serializers.CharField(read_only=True, required=False)
    currency = serializers.CharField(read_only=True, required=False)
    details_submitted = serializers.BooleanField(read_only=True, required=False)
    charges_enabled = serializers.BooleanField(read_only=True, required=False)
    payouts_enabled = serializers.BooleanField(read_only=True, required=False)
    status = serializers.CharField(read_only=True, required=False)
    dashboard_url = serializers.CharField(read_only=True, allow_null=True, required=False)
    requirements = serializers.JSONField(read_only=True, required=False)
    detail = serializers.CharField(read_only=True, required=False)
    created_at = serializers.DateTimeField(read_only=True, required=False)
    updated_at = serializers.DateTimeField(read_only=True, required=False)


class WalletTransactionSerializer(serializers.ModelSerializer):
    class Meta:
        model = WalletTransaction
        fields = [
            'id',
            'booking',
            'payout_request',
            'transaction_type',
            'gross_amount',
            'commission_rate',
            'commission_amount',
            'amount',
            'description',
            'created_at'
        ]
        read_only_fields = fields


class PayoutRequestSerializer(serializers.ModelSerializer):
    class Meta:
        model = PayoutRequest
        fields = [
            'id',
            'amount',
            'currency',
            'status',
            'stripe_transfer_id',
            'rejection_reason',
            'requested_at',
            'processed_at'
        ]
        read_only_fields = fields


class CreatePayoutRequestSerializer(serializers.Serializer):
    amount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal('0.01'))


class CoachWalletOverviewSerializer(serializers.Serializer):
    wallet_id = serializers.UUIDField(read_only=True)
    coach_id = serializers.UUIDField(read_only=True)
    pending_balance = serializers.CharField(read_only=True)
    withdrawable_balance = serializers.CharField(read_only=True)
    total_balance = serializers.CharField(read_only=True)
    currency = serializers.CharField(read_only=True)
    stripe_payouts_enabled = serializers.BooleanField(read_only=True)
    recent_transactions = serializers.ListField(read_only=True)
    recent_payouts = serializers.ListField(read_only=True)


class CompleteBookingResponseSerializer(serializers.Serializer):
    id = serializers.UUIDField(read_only=True)
    status = serializers.CharField(read_only=True)
    detail = serializers.CharField(read_only=True)


class CoachBidCreateSerializer(serializers.Serializer):
    slot = serializers.IntegerField(min_value=1, max_value=4, required=True)
    amount = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal('0.01'), required=True)


class LotteryTicketBuySerializer(serializers.Serializer):
    ticket_count = serializers.IntegerField(min_value=1, max_value=10000, required=True)


class LotteryTicketVerifySerializer(serializers.Serializer):
    purchase_id = serializers.CharField(required=True)


class JoinBookingSessionRequestSerializer(serializers.Serializer):
    session_id = serializers.UUIDField(required=False, help_text="Booking Session ID (if not provided in URL path)")
    uid = serializers.IntegerField(required=False, min_value=1, help_text="Optional custom Agora numeric user ID")


class JoinBookingSessionParticipantSerializer(serializers.Serializer):
    id = serializers.UUIDField(read_only=True)
    email = serializers.EmailField(read_only=True, required=False)
    full_name = serializers.CharField(read_only=True, required=False)
    avatar = serializers.SerializerMethodField()

    def get_avatar(self, obj):
        avatar = obj.get('avatar') if isinstance(obj, dict) else getattr(obj, 'avatar', None)
        return build_absolute_avatar_url(avatar, self.context)


class JoinBookingSessionCoachSerializer(serializers.Serializer):
    id = serializers.UUIDField(read_only=True)
    user_id = serializers.UUIDField(read_only=True)
    name = serializers.CharField(read_only=True)
    avatar = serializers.SerializerMethodField()

    def get_avatar(self, obj):
        avatar = obj.get('avatar') if isinstance(obj, dict) else getattr(obj, 'avatar', None)
        return build_absolute_avatar_url(avatar, self.context)


class JoinBookingSessionServiceSerializer(serializers.Serializer):
    id = serializers.UUIDField(read_only=True)
    title = serializers.CharField(read_only=True)
    duration = serializers.IntegerField(read_only=True)


class JoinBookingSessionResponseSerializer(serializers.Serializer):
    session_id = serializers.UUIDField(read_only=True)
    channel_name = serializers.CharField(read_only=True)
    agora_app_id = serializers.CharField(read_only=True)
    token = serializers.CharField(read_only=True)
    uid = serializers.IntegerField(read_only=True)
    account = serializers.CharField(read_only=True)
    role = serializers.CharField(read_only=True)
    session_start_time = serializers.DateTimeField(read_only=True)
    session_end_time = serializers.DateTimeField(read_only=True)
    token_expires_at = serializers.DateTimeField(read_only=True)
    remaining_seconds = serializers.IntegerField(read_only=True)
    is_coach = serializers.BooleanField(read_only=True)
    participant_role = serializers.CharField(read_only=True)
    coach = JoinBookingSessionCoachSerializer(read_only=True)
    user = JoinBookingSessionParticipantSerializer(read_only=True)
    service = JoinBookingSessionServiceSerializer(read_only=True)


class CoachColdMessageCreditSerializer(serializers.Serializer):
    coach_id = serializers.UUIDField(read_only=True)
    coach_name = serializers.CharField(read_only=True, allow_blank=True)
    balance = serializers.IntegerField(read_only=True)
    cold_message_credits = serializers.IntegerField(source='balance', read_only=True)
    updated_at = serializers.DateTimeField(read_only=True)


class CoachFollowUpSerializer(serializers.ModelSerializer):
    frequency_display = serializers.SerializerMethodField()
    days_interval = serializers.IntegerField(read_only=True)

    class Meta:
        model = CoachFollowUp
        fields = [
            'id',
            'frequency',
            'frequency_display',
            'days_interval',
            'message',
            'is_active',
            'created_at',
            'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at', 'frequency_display', 'days_interval']

    def get_frequency_display(self, obj):
        return obj.get_frequency_display()


class CoachFollowUpCreateSerializer(serializers.Serializer):
    message = serializers.CharField(required=True, allow_blank=False, trim_whitespace=True)
    frequency = serializers.CharField(required=False, allow_blank=False, allow_null=True)
    # Preferred for free-form schedules: coaches send any day count (1, 2, 15…).
    days = serializers.IntegerField(required=False, min_value=1, max_value=3650)
    frequencies = serializers.ListField(
        child=serializers.CharField(allow_blank=False),
        required=False,
        allow_empty=False
    )
    is_active = serializers.BooleanField(required=False, default=True)

    def validate(self, attrs):
        frequency = attrs.get('frequency')
        frequencies = attrs.get('frequencies')
        days = attrs.get('days')

        if days is not None and not frequency:
            attrs['frequency'] = f'{int(days)}_days'
            frequency = attrs['frequency']

        if not frequency and not frequencies:
            raise serializers.ValidationError(
                "Provide 'days', 'frequency', or 'frequencies'."
            )

        return attrs


class CoachFollowUpUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = CoachFollowUp
        fields = ['message', 'is_active']
        extra_kwargs = {
            'message': {'required': False, 'allow_blank': False},
            'is_active': {'required': False},
        }


class CoachFollowUpOptionSerializer(serializers.Serializer):
    value = serializers.CharField(read_only=True)
    label = serializers.CharField(read_only=True)
    days = serializers.IntegerField(read_only=True)
    is_configured = serializers.BooleanField(read_only=True)
    configured_follow_up = serializers.DictField(read_only=True, allow_null=True)


class CoachActiveStatusSerializer(serializers.Serializer):
    action = serializers.ChoiceField(
        choices=['inactive', 'active', 'deactivate', 'reactivate'],
        required=False,
        allow_null=True,
        help_text="Optional action: 'inactive' to deactivate, 'active' to reactivate. If omitted, toggles current status."
    )


class CoachActiveStatusResponseSerializer(serializers.Serializer):
    status = serializers.CharField()
    is_active = serializers.BooleanField()
    message = serializers.CharField()


class RequestRescheduleSerializer(serializers.Serializer):
    date = serializers.DateField(required=True)
    start_time = serializers.TimeField(required=True)
    reason = serializers.CharField(required=False, allow_blank=True, allow_null=True)

    def validate_date(self, value):
        from django.utils.timezone import now
        if value < now().date():
            raise serializers.ValidationError("Reschedule date must be today or in the future.")
        return value


class RescheduleRejectSerializer(serializers.Serializer):
    reason = serializers.CharField(required=False, allow_blank=True, allow_null=True)


class BookingRescheduleRequestSerializer(serializers.ModelSerializer):
    booking_id = serializers.UUIDField(source='booking.id', read_only=True)
    requested_by_id = serializers.UUIDField(source='requested_by.id', read_only=True)
    requested_by_role = serializers.SerializerMethodField()
    direction = serializers.SerializerMethodField()
    client = serializers.SerializerMethodField()
    coach = serializers.SerializerMethodField()
    service = serializers.SerializerMethodField()

    class Meta:
        model = BookingRescheduleRequest
        fields = [
            'id',
            'booking_id',
            'requested_by_id',
            'requested_by_role',
            'direction',
            'status',
            'original_start_time',
            'original_end_time',
            'desired_start_time',
            'desired_end_time',
            'reason',
            'reject_reason',
            'created_at',
            'updated_at',
            'responded_at',
            'client',
            'coach',
            'service',
        ]

    def get_requested_by_role(self, obj):
        coach = getattr(obj.booking, 'coach', None)
        if coach and obj.requested_by_id == coach.user_id:
            return 'coach'
        return 'user'

    def get_direction(self, obj):
        request = self.context.get('request')
        if request and getattr(request, 'user', None) and request.user.is_authenticated:
            return 'outgoing' if request.user.id == obj.requested_by_id else 'incoming'
        return None

    def get_client(self, obj):
        user = getattr(obj.booking, 'user', None) or obj.requested_by
        if not user:
            return None
        profile = getattr(user, 'profile', None)
        avatar_url = None
        if profile and profile.avatar:
            avatar_url = build_absolute_avatar_url(profile.avatar, self.context)
        return {
            'id': str(user.id),
            'name': getattr(profile, 'full_name', None) or user.email,
            'email': user.email,
            'avatar': avatar_url,
        }

    def get_coach(self, obj):
        coach = getattr(obj.booking, 'coach', None)
        if not coach:
            return None
        avatar_url = None
        if coach.avatar:
            avatar_url = build_absolute_avatar_url(coach.avatar, self.context)
        return {
            'id': str(coach.id),
            'name': coach.name or (coach.user.email if hasattr(coach, 'user') else None),
            'avatar': avatar_url,
        }

    def get_service(self, obj):
        service = getattr(obj.booking, 'service', None)
        if not service:
            return None
        return {
            'id': str(service.id),
            'title': service.title,
            'duration': service.duration,
            'price': str(service.price),
        }










