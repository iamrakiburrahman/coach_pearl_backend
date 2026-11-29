from django.utils import timezone
from datetime import timedelta
from apps.user.models import Timer, UserProfile

def get_user_profile(user) -> UserProfile | None:
    try:
        return user.profile
    except (UserProfile.DoesNotExist, AttributeError):
        return None

def get_running_timer(user) -> Timer | None:
    profile = get_user_profile(user)
    if not profile:
        return None
    return Timer.objects.filter(user_profile=profile, completed=False).first()

def create_new_timer(user) -> Timer | None:
    profile = get_user_profile(user)
    if not profile:
        return None
    timer = Timer.objects.create(
        user_profile=profile,
        started_at=timezone.now()
    )
    return timer

def stop_exisitng_timers(user) -> bool:
    profile = get_user_profile(user)
    if not profile:
        return False
    updated = Timer.objects.filter(
        user_profile=profile,
        completed=False
    ).update(
        ended_at=timezone.now(),
        completed=True
    )
    return updated > 0

def create_initial_timer(user, no_contact_days: int = 0) -> Timer | None:
    profile = get_user_profile(user)
    if not profile:
        return None
    timer = get_running_timer(user)
    if timer:
        return timer
    if no_contact_days is None:
        no_contact_days = 0
    timer = Timer.objects.create(user_profile=profile)
    timer.started_at = timezone.now() - timedelta(days=no_contact_days)
    timer.save()
    return timer
