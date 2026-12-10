from decimal import Decimal
from rest_framework import serializers
from .models import ServicePayment, Plan, Subscription
from .enums import (
    UserPlanFeature,
    CoachPlanFeature,
    PlanFeature,
    FEATURE_CONFIG,
    ALLOWED_PLAN_FEATURES,
    normalize_feature_name_or_key,
)

class MockPaymentWebhookSerializer(serializers.Serializer):
    transaction_id = serializers.CharField(max_length=255, required=True)
    status = serializers.ChoiceField(choices=['SUCCEEDED', 'FAILED', 'PENDING', 'succeeded', 'failed', 'pending'], required=True)

    def validate_status(self, value):
        return value.upper()

class ServicePaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = ServicePayment
        fields = ['id', 'booking', 'user', 'coach', 'amount', 'currency', 'payment_method', 'transaction_id', 'status', 'paid_at']

class PlanFeatureSerializer(serializers.Serializer):
    feature_key = serializers.CharField(max_length=100, required=False)
    feature_name = serializers.CharField(max_length=255, required=False)
    name = serializers.CharField(max_length=255, required=False)
    uses_limit = serializers.IntegerField(required=False, allow_null=True, min_value=-1, default=None)
    is_active = serializers.BooleanField(required=False, default=True)

    def validate(self, attrs):
        raw_feature = attrs.get('feature_key') or attrs.get('feature_name') or attrs.get('name')
        if not raw_feature or not str(raw_feature).strip():
            raise serializers.ValidationError({"feature_name": "This field is required and cannot be blank."})

        canonical_key = normalize_feature_name_or_key(str(raw_feature))
        if not canonical_key or canonical_key not in FEATURE_CONFIG:
            valid_options = ", ".join(cfg['label'] for cfg in FEATURE_CONFIG.values())
            raise serializers.ValidationError({
                "feature_name": f"'{raw_feature}' is not a recognized feature. Valid features are: {valid_options}."
            })

        feature_meta = FEATURE_CONFIG[canonical_key]

        uses_limit = attrs.get('uses_limit', None)
        if not feature_meta['supports_uses_limit']:
            if uses_limit is not None:
                raise serializers.ValidationError({
                    "uses_limit": f"Feature '{feature_meta['label']}' is a toggle-only feature and does not support uses_limit (must be null)."
                })
            uses_limit = None

        is_active = attrs.get('is_active', True)

        attrs['feature_key'] = feature_meta['key']
        attrs['feature_name'] = feature_meta['label']
        attrs['name'] = feature_meta['label']
        attrs['uses_limit'] = uses_limit
        attrs['is_active'] = is_active
        return attrs

    def to_representation(self, instance):
        if isinstance(instance, str):
            canonical_key = normalize_feature_name_or_key(instance)
            if canonical_key and canonical_key in FEATURE_CONFIG:
                meta = FEATURE_CONFIG[canonical_key]
                return {
                    "feature_key": meta['key'],
                    "feature_name": meta['label'],
                    "name": meta['label'],
                    "uses_limit": None,
                    "is_active": True,
                }
            return {
                "feature_key": instance,
                "feature_name": instance,
                "name": instance,
                "uses_limit": None,
                "is_active": True,
            }
        if isinstance(instance, dict):
            raw_feature = instance.get('feature_key') or instance.get('feature_name') or instance.get('name') or ''
            canonical_key = normalize_feature_name_or_key(str(raw_feature))
            if canonical_key and canonical_key in FEATURE_CONFIG:
                meta = FEATURE_CONFIG[canonical_key]
                return {
                    "feature_key": meta['key'],
                    "feature_name": meta['label'],
                    "name": meta['label'],
                    "uses_limit": instance.get('uses_limit', None),
                    "is_active": instance.get('is_active', True),
                }
            return {
                "feature_key": raw_feature,
                "feature_name": raw_feature,
                "name": raw_feature,
                "uses_limit": instance.get('uses_limit', None),
                "is_active": instance.get('is_active', True),
            }
        return super().to_representation(instance)


class PlanSerializer(serializers.ModelSerializer):
    type = serializers.ChoiceField(choices=Plan.PlanType.choices, required=False)
    billing_cycle = serializers.ChoiceField(
        choices=Plan.BillingCycle.choices,
        required=False,
        default=Plan.BillingCycle.MONTHLY
    )
    features = PlanFeatureSerializer(many=True, required=True)
    product_ids = serializers.JSONField(required=False, default=dict)
    discounted_price = serializers.SerializerMethodField()
    discount_amount = serializers.SerializerMethodField()
    discount_name = serializers.SerializerMethodField()

    class Meta:
        model = Plan
        fields = [
            'id',
            'name',
            'price',
            'currency',
            'type',
            'features',
            'product_ids',
            'is_active',
            'billing_cycle',
            'discounted_price',
            'discount_amount',
            'discount_name',
        ]
        read_only_fields = ['id', 'discounted_price', 'discount_amount', 'discount_name']

    def _get_eligible_discount(self, obj):
        cache_attr = '_eligible_discount_cache'
        cache = getattr(self, cache_attr, None)
        if cache is None:
            cache = {}
            setattr(self, cache_attr, cache)
        if obj.id in cache:
            return cache[obj.id]

        request = self.context.get('request')
        result = None
        if request and hasattr(request, 'user') and request.user.is_authenticated:
            from apps.finance.services.discount_service import find_eligible_discount
            result = find_eligible_discount(user=request.user, plan=obj)
        cache[obj.id] = result
        return result

    def get_discounted_price(self, obj):
        eligible = self._get_eligible_discount(obj)
        if eligible:
            _, _, final_amount = eligible
            return str(final_amount)
        return None

    def get_discount_amount(self, obj):
        eligible = self._get_eligible_discount(obj)
        if eligible:
            _, discount_amount, _ = eligible
            return str(discount_amount)
        return None

    def get_discount_name(self, obj):
        eligible = self._get_eligible_discount(obj)
        if eligible:
            discount_obj, _, _ = eligible
            return discount_obj.name
        return None

    def to_internal_value(self, data):
        mutable_data = data.copy() if hasattr(data, 'copy') else dict(data)
        if 'billing_cycle' in mutable_data and isinstance(mutable_data['billing_cycle'], str):
            clean_bc = mutable_data['billing_cycle'].strip().upper().replace(' ', '_').replace('-', '_')
            mapping = {
                'WEEKLY': Plan.BillingCycle.WEEKLY,
                'BI_WEEKLY': Plan.BillingCycle.BI_WEEKLY,
                'BIWEEKLY': Plan.BillingCycle.BI_WEEKLY,
                'MONTHLY': Plan.BillingCycle.MONTHLY,
                '3_MONTHS': Plan.BillingCycle.THREE_MONTHS,
                'THREE_MONTHS': Plan.BillingCycle.THREE_MONTHS,
                '3_MONTH': Plan.BillingCycle.THREE_MONTHS,
                'QUARTERLY': Plan.BillingCycle.THREE_MONTHS,
                '6_MONTHS': Plan.BillingCycle.SIX_MONTHS,
                'SIX_MONTHS': Plan.BillingCycle.SIX_MONTHS,
                '6_MONTH': Plan.BillingCycle.SIX_MONTHS,
                'SEMI_ANNUALLY': Plan.BillingCycle.SIX_MONTHS,
                'YEARLY': Plan.BillingCycle.YEARLY,
                'ANNUALLY': Plan.BillingCycle.YEARLY,
            }
            if clean_bc in mapping:
                mutable_data['billing_cycle'] = mapping[clean_bc]
        return super().to_internal_value(mutable_data)

    def validate_features(self, value):
        if not isinstance(value, list):
            raise serializers.ValidationError("Features must be a list of feature objects.")
        return value

    def validate(self, attrs):
        plan_type = attrs.get('type')
        if not plan_type and self.instance:
            plan_type = self.instance.type
        if not plan_type and 'view' in self.context and hasattr(self.context['view'], 'kwargs'):
            plan_type = self.context['view'].kwargs.get('plan_type')
        if not plan_type and 'plan_type' in self.context:
            plan_type = self.context['plan_type']

        if plan_type:
            plan_type_upper = str(plan_type).upper()
            if plan_type_upper in ALLOWED_PLAN_FEATURES:
                allowed_map = ALLOWED_PLAN_FEATURES[plan_type_upper]
                features = attrs.get('features')
                if features is not None and isinstance(features, list):
                    seen_keys = set()
                    for feat in features:
                        f_key = feat.get('feature_key')
                        f_name = feat.get('feature_name', f_key)
                        if f_key not in allowed_map:
                            allowed_labels = ", ".join(allowed_map.values())
                            raise serializers.ValidationError({
                                "features": f"Feature '{f_name}' is not allowed for {plan_type_upper} plans. Allowed features: {allowed_labels}."
                            })
                        if f_key in seen_keys:
                            raise serializers.ValidationError({
                                "features": f"Duplicate feature '{f_name}' found in features list."
                            })
                        seen_keys.add(f_key)
        return attrs

    def validate_product_ids(self, value):
        if value is None:
            return {}
        if not isinstance(value, dict):
            raise serializers.ValidationError("Product IDs must be a dictionary/object mapping platform names to product identifiers.")
        
        normalized_product_ids = {}
        for platform, prod_id in value.items():
            if not isinstance(platform, str) or not str(platform).strip():
                raise serializers.ValidationError("Platform keys in product_ids must be non-empty strings.")
            if prod_id is not None and not isinstance(prod_id, str):
                raise serializers.ValidationError(f"Product ID for platform '{platform}' must be a string or null.")
            normalized_product_ids[str(platform).strip()] = str(prod_id).strip() if prod_id is not None else None
        return normalized_product_ids

class SubscriptionSerializer(serializers.ModelSerializer):
    plan = PlanSerializer(read_only=True)

    class Meta:
        model = Subscription
        fields = [
            'id',
            'user',
            'plan',
            'status',
            'transaction_id',
            'starts_at',
            'ends_at',
            'auto_renew',
            'created_at',
        ]
        read_only_fields = fields

class SubscribeCheckoutSerializer(serializers.Serializer):
    plan_id = serializers.UUIDField(required=True)
    discount_code = serializers.CharField(required=False, allow_blank=True, allow_null=True, default=None)
    payment_mode = serializers.ChoiceField(
        choices=['checkout_session', 'payment_sheet'],
        required=False,
        default='checkout_session',
    )


class SubscriptionConfirmSerializer(serializers.Serializer):
    subscription_id = serializers.UUIDField(required=False, allow_null=True, default=None)


class VerifyIAPSubscriptionSerializer(serializers.Serializer):
    plan_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    platform = serializers.ChoiceField(choices=['ios', 'android'], required=True)
    product_id = serializers.CharField(required=True, max_length=255)
    transaction_id = serializers.CharField(required=False, allow_blank=True, default='')
    purchase_token = serializers.CharField(required=False, allow_blank=True, default='')
    receipt_data = serializers.CharField(required=False, allow_blank=True, default='')
    discount_code = serializers.CharField(required=False, allow_blank=True, allow_null=True, default=None)

    def validate(self, attrs):
        tx = (attrs.get('transaction_id') or '').strip()
        token = (attrs.get('purchase_token') or '').strip()
        receipt = (attrs.get('receipt_data') or '').strip()
        if not tx and not token and not receipt:
            raise serializers.ValidationError({
                'detail': 'At least one of transaction_id, purchase_token, or receipt_data is required.'
            })
        return attrs


class DiscountCheckSerializer(serializers.Serializer):
    plan_id = serializers.UUIDField(required=True)
    discount_code = serializers.CharField(required=False, allow_blank=True, allow_null=True, default=None)


class AttachPaymentMethodSerializer(serializers.Serializer):
    payment_method_id = serializers.CharField(required=True, max_length=255)


class CallPreAuthorizationRequestSerializer(serializers.Serializer):
    coach_id = serializers.UUIDField(required=True)
    duration_minutes = serializers.IntegerField(required=False, default=15, min_value=1)


class CallAuthorizationSerializer(serializers.ModelSerializer):
    coach_name = serializers.SerializerMethodField()
    coach_user_id = serializers.UUIDField(source='coach.user_id', read_only=True)

    class Meta:
        from apps.finance.models import CallAuthorization
        model = CallAuthorization
        fields = [
            'id',
            'user',
            'coach',
            'coach_user_id',
            'coach_name',
            'call',
            'stripe_payment_intent_id',
            'client_secret',
            'status',
            'rate_per_minute',
            'authorized_amount',
            'duration_authorized_seconds',
            'captured_amount',
            'commission_rate',
            'platform_fee',
            'coach_earning',
            'created_at',
            'captured_at',
        ]
        read_only_fields = fields

    def get_coach_name(self, obj):
        return getattr(obj.coach, 'name', '') or str(obj.coach_id)


class TextPreAuthorizationRequestSerializer(serializers.Serializer):
    hold_amount = serializers.DecimalField(max_digits=10, decimal_places=2, required=False, default=Decimal('30.00'), min_value=Decimal('1.00'))


class TextAuthorizationSerializer(serializers.ModelSerializer):
    remaining_amount = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)

    class Meta:
        from apps.finance.models import TextAuthorization
        model = TextAuthorization
        fields = [
            'id',
            'user',
            'stripe_payment_intent_id',
            'client_secret',
            'status',
            'authorized_amount',
            'used_amount',
            'remaining_amount',
            'captured_amount',
            'valid_until',
            'created_at',
            'settled_at',
        ]
        read_only_fields = fields


class TextMessageUsageSerializer(serializers.ModelSerializer):
    coach_name = serializers.SerializerMethodField()

    class Meta:
        from apps.finance.models import TextMessageUsage
        model = TextMessageUsage
        fields = [
            'id',
            'text_authorization',
            'message',
            'sender',
            'coach',
            'coach_name',
            'rate',
            'amount',
            'commission_rate',
            'platform_fee',
            'coach_earning',
            'is_settled',
            'created_at',
        ]
        read_only_fields = fields

    def get_coach_name(self, obj):
        return getattr(obj.coach, 'name', '') or str(obj.coach_id)

