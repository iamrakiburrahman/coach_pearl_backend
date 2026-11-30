import datetime
from decimal import Decimal
from django.utils import timezone
from django.db.models import Sum
from apps.main.models import SiteSetting
from apps.finance.models import Plan, Subscription

def get_dashboard_settings_data() -> dict:
    """
    Returns admin site settings data:
    - session_commission: current session commission percentage from SiteSetting
    - subscription_plans: list of plans with 30-day stats (active subscriptions count & revenue)
    """
    site_setting = SiteSetting.get_settings()
    thirty_days_ago = timezone.now() - datetime.timedelta(days=30)
    
    plans = Plan.objects.all().order_by('type', 'name')
    plan_stats_list = []
    
    for plan in plans:
        active_subs = Subscription.objects.filter(
            plan=plan,
            status=Subscription.SubscriptionStatus.ACTIVE,
            created_at__gte=thirty_days_ago
        )
        active_count = active_subs.count()
        
        revenue_sum = active_subs.aggregate(total=Sum('plan__price'))['total']
        if revenue_sum is None:
            revenue_sum = Decimal('0.00')

        plan_stats_list.append({
            "id": str(plan.id),
            "plan_name": plan.name,
            "type": plan.type,
            "price": f"{plan.price:.2f}",
            "currency": plan.currency,
            "billing_cycle": plan.billing_cycle,
            "active_subscriptions_last_30_days": active_count,
            "revenue_last_30_days": f"{revenue_sum:.2f}"
        })
        
    return {
        "session_commission": f"{site_setting.session_commision:.2f}",
        "call_commission_percentage": f"{site_setting.call_commission_percentage:.2f}",
        "text_commission_percentage": f"{site_setting.text_commission_percentage:.2f}",
        "support_email": site_setting.support_email or "support@strongby2.com",
        "subscription_plans": plan_stats_list
    }


def update_site_session_commission(
    commission: Decimal = None,
    call_commission: Decimal = None,
    text_commission: Decimal = None,
    support_email: str = None,
) -> SiteSetting:
    """
    Updates and saves session, call/minute, text commissions, and support email in SiteSetting.
    """
    site_setting = SiteSetting.get_settings()
    if commission is not None:
        site_setting.session_commision = commission
    if call_commission is not None:
        site_setting.call_commission_percentage = call_commission
    if text_commission is not None:
        site_setting.text_commission_percentage = text_commission
    if support_email is not None:
        site_setting.support_email = support_email.strip()
    site_setting.save()
    return site_setting

