from django.core.cache import cache
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver
from .models import BiddingAutomationConfig, BiddingSession, CoachStripeAccount
from .services.stripe_connect import delete_stripe_connected_account

BIDDING_ROLLOVER_CACHE_KEY = "bidding:rollover_state"


@receiver(post_delete, sender=CoachStripeAccount)
def on_coach_stripe_account_delete(sender, instance, **kwargs):
    """
    When a CoachStripeAccount object is deleted, trigger the Stripe connected account deletion API.
    """
    if instance.stripe_account_id:
        delete_stripe_connected_account(instance.stripe_account_id)


@receiver(post_save, sender=BiddingSession)
@receiver(post_delete, sender=BiddingSession)
@receiver(post_save, sender=BiddingAutomationConfig)
@receiver(post_delete, sender=BiddingAutomationConfig)
def invalidate_bidding_rollover_cache_signal(sender, **kwargs):
    """
    Keep cached rollover state consistent whenever bidding sessions or automation
    configs are modified or deleted (including direct ORM/admin edits and tests).
    """
    try:
        cache.delete(BIDDING_ROLLOVER_CACHE_KEY)
    except Exception:
        pass
