from typing import Optional
from rest_framework.exceptions import ValidationError
from django.shortcuts import get_object_or_404
from django.db.models import QuerySet
from apps.finance.models import Plan
from apps.finance.enums import (
    UserPlanFeature,
    CoachPlanFeature,
    PlanFeature,
    FEATURE_CONFIG,
    ALLOWED_PLAN_FEATURES,
    normalize_feature_name_or_key,
)

def validate_plan_type(plan_type: str) -> str:
    """
    Validates and normalizes plan_type.
    """
    plan_type_upper = plan_type.upper()
    if plan_type_upper not in Plan.PlanType.values:
        raise ValidationError({"detail": f"Invalid plan type '{plan_type}'. Supported types are: {', '.join(Plan.PlanType.values).lower()}."})
    return plan_type_upper

def validate_plan_features(features: list, plan_type: Optional[str] = None) -> list[dict]:
    """
    Validates and normalizes plan features.
    Features must be a list of items where each item contains:
    - feature_key / feature_name / name (str, required)
    - uses_limit (int or None, optional; must be null for toggle-only features like Daily Wisdom)
    - is_active (bool, optional, default=True)
    """
    if not isinstance(features, list):
        raise ValidationError({"features": "Features must be a list of feature items."})
    
    plan_type_upper = plan_type.upper() if plan_type else None
    if plan_type_upper and plan_type_upper not in ALLOWED_PLAN_FEATURES:
        raise ValidationError({"detail": f"Invalid plan type '{plan_type}'. Supported types are: {', '.join(Plan.PlanType.values).lower()}."})
    
    allowed_map = ALLOWED_PLAN_FEATURES.get(plan_type_upper) if plan_type_upper else None

    validated_features = []
    seen_keys = set()
    for index, item in enumerate(features):
        if not isinstance(item, dict):
            raise ValidationError({"features": f"Feature item at index {index} must be an object with feature details."})
        
        raw_feature = item.get('feature_key') or item.get('feature_name') or item.get('name')
        if not raw_feature or not str(raw_feature).strip():
            raise ValidationError({"features": f"Feature item at index {index} must have a valid 'feature_key' or 'feature_name'."})
        
        canonical_key = normalize_feature_name_or_key(str(raw_feature))
        if not canonical_key or canonical_key not in FEATURE_CONFIG:
            valid_options = ", ".join(cfg['label'] for cfg in FEATURE_CONFIG.values())
            raise ValidationError({"features": f"Feature item at index {index} has unrecognized feature '{raw_feature}'. Valid features are: {valid_options}."})

        feature_meta = FEATURE_CONFIG[canonical_key]

        if allowed_map is not None and canonical_key not in allowed_map:
            allowed_labels = ", ".join(allowed_map.values())
            raise ValidationError({
                "features": f"Feature '{feature_meta['label']}' is not allowed for {plan_type_upper} plans. Allowed features: {allowed_labels}."
            })

        if canonical_key in seen_keys:
            raise ValidationError({"features": f"Duplicate feature '{feature_meta['label']}' found at index {index}."})
        seen_keys.add(canonical_key)

        uses_limit = item.get('uses_limit', None)
        if not feature_meta['supports_uses_limit']:
            if uses_limit is not None:
                raise ValidationError({"features": f"Feature '{feature_meta['label']}' is a toggle-only feature and does not support uses_limit (must be null)."})
            uses_limit = None
        elif uses_limit is not None:
            try:
                uses_limit = int(uses_limit)
                if uses_limit < -1:
                    raise ValueError()
            except (ValueError, TypeError):
                raise ValidationError({"features": f"Feature '{feature_meta['label']}' has invalid 'uses_limit'. It must be an integer >= -1 (-1 indicates unlimited) or null."})
        
        is_active = item.get('is_active', True)
        if not isinstance(is_active, bool):
            if str(is_active).lower() in ['true', '1']:
                is_active = True
            elif str(is_active).lower() in ['false', '0']:
                is_active = False
            else:
                raise ValidationError({"features": f"Feature '{feature_meta['label']}' has invalid 'is_active'. It must be a boolean."})
        
        validated_features.append({
            "feature_key": feature_meta['key'],
            "feature_name": feature_meta['label'],
            "name": feature_meta['label'],
            "uses_limit": uses_limit,
            "is_active": is_active,
        })
    return validated_features

def list_plans_by_type(plan_type: str) -> QuerySet[Plan]:
    """
    Lists plans filtered by plan type.
    """
    plan_type_upper = validate_plan_type(plan_type)
    return Plan.objects.filter(type=plan_type_upper)

BILLING_CYCLE_DURATION_DAYS = {
    Plan.BillingCycle.WEEKLY: 7,
    Plan.BillingCycle.BI_WEEKLY: 14,
    Plan.BillingCycle.MONTHLY: 30,
    Plan.BillingCycle.THREE_MONTHS: 90,
    Plan.BillingCycle.SIX_MONTHS: 180,
    Plan.BillingCycle.YEARLY: 365,
}

def create_plan(plan_type: str, validated_data: dict) -> Plan:
    """
    Creates a new plan for a specific plan type.
    """
    plan_type_upper = validate_plan_type(plan_type)
    validated_data['type'] = plan_type_upper
    
    if 'features' in validated_data:
        validated_data['features'] = validate_plan_features(validated_data['features'], plan_type=plan_type_upper)
    
    # Map billing_cycle to duration_days
    billing_cycle = validated_data.get('billing_cycle', Plan.BillingCycle.MONTHLY)
    if 'duration_days' not in validated_data:
        validated_data['duration_days'] = BILLING_CYCLE_DURATION_DAYS.get(billing_cycle, 30)
        
    return Plan.objects.create(**validated_data)

def update_plan(plan_type: str, plan_id: str, validated_data: dict) -> Plan:
    """
    Updates an existing plan filtered by plan type.
    """
    plan_type_upper = validate_plan_type(plan_type)
    plan = get_object_or_404(Plan, id=plan_id, type=plan_type_upper)
    
    if 'features' in validated_data:
        validated_data['features'] = validate_plan_features(validated_data['features'], plan_type=plan_type_upper)
    
    # Map billing_cycle to duration_days if updated
    if 'billing_cycle' in validated_data and 'duration_days' not in validated_data:
        billing_cycle = validated_data['billing_cycle']
        validated_data['duration_days'] = BILLING_CYCLE_DURATION_DAYS.get(billing_cycle, 30)
            
    for key, value in validated_data.items():
        setattr(plan, key, value)
    
    plan.type = plan_type_upper  # Ensure type remains plan_type from URL
    plan.save()
    return plan

def delete_plan(plan_type: str, plan_id: str) -> None:
    """
    Deletes an existing plan filtered by plan type.
    """
    plan_type_upper = validate_plan_type(plan_type)
    plan = get_object_or_404(Plan, id=plan_id, type=plan_type_upper)
    plan.delete()
