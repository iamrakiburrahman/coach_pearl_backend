import uuid
import secrets
from datetime import timedelta
from decimal import Decimal
from typing import Optional, Dict, Any, List, Tuple
from django.core.cache import cache
from django.db import transaction
from django.db.models import Q, QuerySet
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime
from rest_framework import serializers

from apps.coaches.models import (
    BiddingAutomationConfig,
    BiddingSession,
    BiddingSlot,
    CoachBid,
    BiddingLotteryTicket,
)
from apps.accounts.utils import build_absolute_avatar_url

BIDDING_ROLLOVER_CACHE_KEY = "bidding:rollover_state"
BIDDING_ROLLOVER_LOCK_KEY = "bidding:rollover_lock"
BIDDING_CACHE_TTL_SECONDS = 300
DEFAULT_CYCLE_MINUTES = 1440  # 24 hours


def invalidate_bidding_rollover_cache() -> None:
    """Clears the cached bidding rollover gate so the next read re-evaluates state."""
    try:
        cache.delete(BIDDING_ROLLOVER_CACHE_KEY)
    except Exception:
        pass


def _sync_bidding_rollover_cache(
    active_session: Optional[BiddingSession],
    config: Optional[BiddingAutomationConfig],
) -> None:
    """Stores minimal O(1) gate state in cache to avoid redundant DB queries per request."""
    state = {
        "session_id": str(active_session.id) if active_session else None,
        "end_ts": active_session.bidding_end_date.timestamp() if active_session else None,
        "is_enabled": bool(config.is_enabled) if config else False,
        "auto_renew": bool(config.auto_renew) if config else False,
    }
    try:
        cache.set(BIDDING_ROLLOVER_CACHE_KEY, state, timeout=BIDDING_CACHE_TTL_SECONDS)
    except Exception:
        pass


def _parse_aware_datetime(value: Any, field_name: str):
    """Parses a string/date/datetime into a timezone-aware datetime."""
    if isinstance(value, str):
        parsed = parse_datetime(value) or parse_date(value)
        if parsed is None:
            raise serializers.ValidationError({field_name: f"Invalid datetime format for {field_name}."})
        value = parsed
    if value is None:
        raise serializers.ValidationError({field_name: f"{field_name} is required."})
    # If a pure date was returned by parse_date, convert to midnight datetime
    if not hasattr(value, 'hour'):
        from datetime import datetime, time as dt_time
        value = datetime.combine(value, dt_time.min)
    if timezone.is_naive(value):
        value = timezone.make_aware(value)
    return value


def _compute_duration_minutes(start_dt, end_dt, default_minutes: int = DEFAULT_CYCLE_MINUTES) -> int:
    """Computes rounded positive integer minutes between two datetimes."""
    diff_seconds = (end_dt - start_dt).total_seconds()
    if diff_seconds <= 0:
        return default_minutes
    return max(1, int(round(diff_seconds / 60)))


def _create_slots_for_session(session: BiddingSession) -> None:
    """Creates the 5 standard BiddingSlot rows (1-4 Bidding, 5 Lottery) for a session."""
    slot_specs = [
        (1, BiddingSlot.SlotType.BIDDING, session.slot_1_min_price),
        (2, BiddingSlot.SlotType.BIDDING, session.slot_2_min_price),
        (3, BiddingSlot.SlotType.BIDDING, session.slot_3_min_price),
        (4, BiddingSlot.SlotType.BIDDING, session.slot_4_min_price),
        (5, BiddingSlot.SlotType.LOTTERY, session.ticket_price),
    ]
    BiddingSlot.objects.bulk_create([
        BiddingSlot(
            bidding_session=session,
            slot_number=slot_num,
            slot_type=slot_type,
            minimum_price=min_price,
        )
        for slot_num, slot_type, min_price in slot_specs
    ])


def _finalize_bidding_session_locked(session: BiddingSession) -> BiddingSession:
    """
    Resolves winners for Slots 1-4 and draws a winning ticket for Slot 5 (Lottery).
    Caller must hold a transaction + row lock on `session`.
    """
    if session.is_finalized:
        return session

    competitive_slots = session.slots.filter(slot_type=BiddingSlot.SlotType.BIDDING).order_by('slot_number')
    for slot in competitive_slots:
        top_bid = slot.bids.filter(
            status__in=[CoachBid.BidStatus.ACTIVE, CoachBid.BidStatus.OUTBID]
        ).order_by('-amount', 'updated_at').first()
        if top_bid:
            slot.winning_coach = top_bid.coach
            slot.winning_bid_amount = top_bid.amount
            slot.save(update_fields=['winning_coach', 'winning_bid_amount'])

            top_bid.status = CoachBid.BidStatus.WON
            top_bid.save(update_fields=['status'])
            slot.bids.exclude(id=top_bid.id).update(status=CoachBid.BidStatus.LOST)

    slot5 = session.slots.filter(slot_number=5, slot_type=BiddingSlot.SlotType.LOTTERY).first()
    if slot5:
        tickets = list(session.lottery_tickets.select_for_update().all())
        if tickets:
            winning_ticket = secrets.choice(tickets)
            winning_ticket.is_winner = True
            winning_ticket.save(update_fields=['is_winner'])

            slot5.winning_coach = winning_ticket.coach
            slot5.winning_ticket = winning_ticket
            slot5.winning_bid_amount = session.ticket_price
            slot5.save(update_fields=['winning_coach', 'winning_ticket', 'winning_bid_amount'])

    session.status = BiddingSession.SessionStatus.CLOSED
    session.is_finalized = True
    session.finalized_at = timezone.now()
    session.save(update_fields=['status', 'is_finalized', 'finalized_at'])
    return session


def _spawn_session_from_config(
    config: BiddingAutomationConfig,
    start_dt,
    auto_generated: bool = True,
    admin_user=None,
) -> BiddingSession:
    """Creates a new ACTIVE BiddingSession and its 5 slots from a BiddingAutomationConfig."""
    cycle_minutes = max(1, int(config.cycle_duration_minutes or DEFAULT_CYCLE_MINUTES))
    featured_minutes = max(1, int(config.featured_duration_minutes or cycle_minutes))

    bidding_start = start_dt
    bidding_end = bidding_start + timedelta(minutes=cycle_minutes)
    featured_start = bidding_end
    featured_end = featured_start + timedelta(minutes=featured_minutes)

    session = BiddingSession.objects.create(
        title=config.title or "Featured Slots Bidding",
        status=BiddingSession.SessionStatus.ACTIVE,
        slot_1_min_price=config.slot_1_min_price,
        slot_2_min_price=config.slot_2_min_price,
        slot_3_min_price=config.slot_3_min_price,
        slot_4_min_price=config.slot_4_min_price,
        ticket_price=config.ticket_price,
        bidding_start_date=bidding_start,
        bidding_end_date=bidding_end,
        featured_start_date=featured_start,
        featured_end_date=featured_end,
        auto_generated=auto_generated,
        cycle_duration_minutes=cycle_minutes,
        created_by=admin_user if admin_user and getattr(admin_user, 'is_authenticated', False) else config.updated_by,
    )
    _create_slots_for_session(session)
    return session


def _get_or_seed_automation_config(lock: bool = False) -> BiddingAutomationConfig:
    """
    Retrieves the singleton BiddingAutomationConfig, seeding it from the most recent
    BiddingSession (if one exists) or defaults when absent.
    """
    qs = BiddingAutomationConfig.objects.order_by('-updated_at')
    if lock:
        qs = qs.select_for_update()
    config = qs.first()
    if config:
        return config

    latest_session = BiddingSession.objects.order_by('-created_at').first()
    if latest_session:
        cycle_minutes = latest_session.cycle_duration_minutes or _compute_duration_minutes(
            latest_session.bidding_start_date, latest_session.bidding_end_date
        )
        featured_minutes = _compute_duration_minutes(
            latest_session.featured_start_date, latest_session.featured_end_date, default_minutes=cycle_minutes
        )
        config = BiddingAutomationConfig.objects.create(
            is_enabled=(latest_session.status == BiddingSession.SessionStatus.ACTIVE),
            auto_renew=(latest_session.status == BiddingSession.SessionStatus.ACTIVE),
            title=latest_session.title,
            cycle_duration_minutes=cycle_minutes,
            featured_duration_minutes=featured_minutes,
            slot_1_min_price=latest_session.slot_1_min_price,
            slot_2_min_price=latest_session.slot_2_min_price,
            slot_3_min_price=latest_session.slot_3_min_price,
            slot_4_min_price=latest_session.slot_4_min_price,
            ticket_price=latest_session.ticket_price,
            updated_by=latest_session.created_by,
        )
    else:
        config = BiddingAutomationConfig.objects.create(
            is_enabled=False,
            auto_renew=True,
            cycle_duration_minutes=DEFAULT_CYCLE_MINUTES,
            featured_duration_minutes=DEFAULT_CYCLE_MINUTES,
        )
    return config


def _sync_config_from_session_values(
    title: str,
    slot_1_price: Decimal,
    slot_2_price: Decimal,
    slot_3_price: Decimal,
    slot_4_price: Decimal,
    ticket_price: Decimal,
    cycle_minutes: int,
    featured_minutes: int,
    is_enabled: Optional[bool] = None,
    auto_renew: Optional[bool] = None,
    admin_user=None,
) -> BiddingAutomationConfig:
    """Creates or updates the BiddingAutomationConfig to match admin-configured session settings."""
    config = BiddingAutomationConfig.objects.select_for_update().order_by('-updated_at').first()
    if not config:
        config = BiddingAutomationConfig(
            is_enabled=True if is_enabled is None else is_enabled,
            auto_renew=True if auto_renew is None else auto_renew,
        )
    else:
        if is_enabled is not None:
            config.is_enabled = is_enabled
        if auto_renew is not None:
            config.auto_renew = auto_renew

    config.title = title
    config.slot_1_min_price = slot_1_price
    config.slot_2_min_price = slot_2_price
    config.slot_3_min_price = slot_3_price
    config.slot_4_min_price = slot_4_price
    config.ticket_price = ticket_price
    config.cycle_duration_minutes = max(1, int(cycle_minutes))
    config.featured_duration_minutes = max(1, int(featured_minutes))
    if admin_user and getattr(admin_user, 'is_authenticated', False):
        config.updated_by = admin_user
    config.save()
    return config


def ensure_bidding_cycle_up_to_date(force_check: bool = False) -> bool:
    """
    Cache-gated, concurrency-safe rollover check.
    - Fast path (0 SQL queries): returns False immediately if cached active session has not expired
      and no rollover is pending.
    - When an active session's `bidding_end_date <= now`, atomically finalizes it and (if automation
      is enabled with auto_renew=True) spawns the next cycle aligned to the configured duration.
    Returns True if any session was finalized or created, False otherwise.
    """
    now = timezone.now()
    if not force_check:
        try:
            cached = cache.get(BIDDING_ROLLOVER_CACHE_KEY)
        except Exception:
            cached = None
        if cached is not None:
            end_ts = cached.get("end_ts")
            session_id = cached.get("session_id")
            should_auto_spawn = bool(cached.get("is_enabled")) and bool(cached.get("auto_renew"))
            if session_id and end_ts and now.timestamp() < float(end_ts):
                return False
            if not session_id and not should_auto_spawn:
                return False

    try:
        acquired_lock = cache.add(BIDDING_ROLLOVER_LOCK_KEY, "1", timeout=30)
    except Exception:
        acquired_lock = False
    if not acquired_lock and not force_check:
        # If Redis itself is unavailable we still allow DB-locked rollover; if lock is genuinely held, skip
        try:
            cache.get(BIDDING_ROLLOVER_LOCK_KEY)
            return False
        except Exception:
            pass

    changed = False
    try:
        with transaction.atomic():
            now = timezone.now()
            config = BiddingAutomationConfig.objects.select_for_update().order_by('-updated_at').first()
            active_sessions = list(
                BiddingSession.objects.select_for_update()
                .filter(status=BiddingSession.SessionStatus.ACTIVE)
                .order_by('bidding_start_date')
            )

            last_expired: Optional[BiddingSession] = None
            remaining_active: Optional[BiddingSession] = None

            for session in active_sessions:
                if session.bidding_end_date <= now:
                    _finalize_bidding_session_locked(session)
                    last_expired = session
                    changed = True
                elif remaining_active is None:
                    remaining_active = session

            if remaining_active is None and config and config.is_enabled and config.auto_renew:
                cycle_minutes = max(1, int(config.cycle_duration_minutes or DEFAULT_CYCLE_MINUTES))
                cycle_delta = timedelta(minutes=cycle_minutes)

                if last_expired is not None:
                    anchor = last_expired.bidding_end_date
                    if anchor <= now:
                        # Advance cleanly in cycle multiples to avoid creating empty past cycles after downtime
                        steps = int((now - anchor) // cycle_delta)
                        next_start = anchor + (steps * cycle_delta)
                    else:
                        next_start = anchor
                else:
                    next_start = now

                remaining_active = _spawn_session_from_config(
                    config=config,
                    start_dt=next_start,
                    auto_generated=True,
                )
                changed = True

            _sync_bidding_rollover_cache(remaining_active, config)
    finally:
        if acquired_lock:
            try:
                cache.delete(BIDDING_ROLLOVER_LOCK_KEY)
            except Exception:
                pass

    return changed


def serialize_bidding_automation_status(
    config: Optional[BiddingAutomationConfig],
    active_session: Optional[BiddingSession],
) -> Dict[str, Any]:
    """Builds the standardized automation status payload for dashboard endpoints."""
    if config is None:
        return {
            "is_enabled": bool(active_session),
            "auto_renew": False,
            "title": active_session.title if active_session else "Featured Slots Bidding",
            "cycle_duration_minutes": (
                active_session.cycle_duration_minutes
                or _compute_duration_minutes(active_session.bidding_start_date, active_session.bidding_end_date)
                if active_session else DEFAULT_CYCLE_MINUTES
            ),
            "featured_duration_minutes": (
                _compute_duration_minutes(active_session.featured_start_date, active_session.featured_end_date)
                if active_session else DEFAULT_CYCLE_MINUTES
            ),
            "slot_1_min_price": f"{active_session.slot_1_min_price:.2f}" if active_session else "0.00",
            "slot_2_min_price": f"{active_session.slot_2_min_price:.2f}" if active_session else "0.00",
            "slot_3_min_price": f"{active_session.slot_3_min_price:.2f}" if active_session else "0.00",
            "slot_4_min_price": f"{active_session.slot_4_min_price:.2f}" if active_session else "0.00",
            "ticket_price": f"{active_session.ticket_price:.2f}" if active_session else "0.00",
            "has_active_session": bool(active_session),
            "active_session_id": str(active_session.id) if active_session else None,
            "active_session_end_date": active_session.bidding_end_date if active_session else None,
            "updated_at": active_session.updated_at if active_session else None,
        }

    return {
        "id": str(config.id),
        "is_enabled": config.is_enabled,
        "auto_renew": config.auto_renew,
        "title": config.title,
        "cycle_duration_minutes": config.cycle_duration_minutes,
        "featured_duration_minutes": config.featured_duration_minutes,
        "slot_1_min_price": f"{config.slot_1_min_price:.2f}",
        "slot_2_min_price": f"{config.slot_2_min_price:.2f}",
        "slot_3_min_price": f"{config.slot_3_min_price:.2f}",
        "slot_4_min_price": f"{config.slot_4_min_price:.2f}",
        "ticket_price": f"{config.ticket_price:.2f}",
        "has_active_session": bool(active_session),
        "active_session_id": str(active_session.id) if active_session else None,
        "active_session_end_date": active_session.bidding_end_date if active_session else None,
        "updated_at": config.updated_at,
    }


def get_bidding_automation_status() -> Dict[str, Any]:
    """Ensures rollover is current and returns the automation config & active session summary."""
    ensure_bidding_cycle_up_to_date()
    config = BiddingAutomationConfig.objects.order_by('-updated_at').first()
    active_session = BiddingSession.objects.filter(status=BiddingSession.SessionStatus.ACTIVE).first()
    return serialize_bidding_automation_status(config, active_session)


def update_bidding_automation_config(data: Dict[str, Any], admin_user=None) -> Dict[str, Any]:
    """
    Updates recurring bidding automation settings and optionally applies price/duration
    updates to the currently active session. Handles turning bidding online or offline.
    """
    with transaction.atomic():
        config = _get_or_seed_automation_config(lock=True)
        prev_enabled = config.is_enabled

        for field in [
            'is_enabled', 'auto_renew', 'title',
            'cycle_duration_minutes', 'featured_duration_minutes',
            'slot_1_min_price', 'slot_2_min_price', 'slot_3_min_price',
            'slot_4_min_price', 'ticket_price',
        ]:
            if field in data and data[field] is not None:
                setattr(config, field, data[field])

        if config.cycle_duration_minutes < 1:
            raise serializers.ValidationError({"cycle_duration_minutes": "Cycle duration must be at least 1 minute."})
        if config.featured_duration_minutes < 1:
            raise serializers.ValidationError({"featured_duration_minutes": "Featured duration must be at least 1 minute."})

        if admin_user and getattr(admin_user, 'is_authenticated', False):
            config.updated_by = admin_user
        config.save()

        now = timezone.now()
        active_sessions = list(
            BiddingSession.objects.select_for_update()
            .filter(status=BiddingSession.SessionStatus.ACTIVE)
            .order_by('bidding_start_date')
        )

        # Finalize any already-expired sessions first
        remaining_active: Optional[BiddingSession] = None
        for s in active_sessions:
            if s.bidding_end_date <= now:
                _finalize_bidding_session_locked(s)
            elif remaining_active is None:
                remaining_active = s

        if not config.is_enabled:
            # Going offline: finalize & close active session immediately
            if remaining_active is not None:
                _finalize_bidding_session_locked(remaining_active)
                remaining_active = None
        else:
            apply_to_active = data.get('apply_to_active_session', True)
            if remaining_active is None and (not prev_enabled or config.auto_renew):
                remaining_active = _spawn_session_from_config(
                    config=config,
                    start_dt=now,
                    auto_generated=False,
                    admin_user=admin_user,
                )
            elif remaining_active is not None and apply_to_active:
                remaining_active.title = config.title
                remaining_active.slot_1_min_price = config.slot_1_min_price
                remaining_active.slot_2_min_price = config.slot_2_min_price
                remaining_active.slot_3_min_price = config.slot_3_min_price
                remaining_active.slot_4_min_price = config.slot_4_min_price
                remaining_active.ticket_price = config.ticket_price
                remaining_active.cycle_duration_minutes = config.cycle_duration_minutes
                remaining_active.save()
                _sync_slot_prices(remaining_active)

        _sync_bidding_rollover_cache(remaining_active, config)

    return serialize_bidding_automation_status(config, remaining_active)


def toggle_bidding_system(is_enabled: bool, admin_user=None) -> Dict[str, Any]:
    """
    Online/Offline master switch for the bidding system.
    - When is_enabled=False: finalizes/closes any currently active session and stops auto-renewal.
    - When is_enabled=True: enables system and starts a new active session if none is running.
    """
    return update_bidding_automation_config(
        data={"is_enabled": bool(is_enabled), "apply_to_active_session": False},
        admin_user=admin_user,
    )


def _sync_slot_prices(session: BiddingSession) -> None:
    """Synchronizes BiddingSlot minimum_price rows with the parent BiddingSession."""
    price_mapping = {
        1: session.slot_1_min_price,
        2: session.slot_2_min_price,
        3: session.slot_3_min_price,
        4: session.slot_4_min_price,
        5: session.ticket_price,
    }
    for slot_num, price in price_mapping.items():
        session.slots.filter(slot_number=slot_num).update(minimum_price=price)


def create_bidding_session(data: Dict[str, Any], admin_user=None) -> BiddingSession:
    """
    Creates a new BiddingSession if no non-expired active session is currently running.
    Auto-finalizes any stale/expired active sessions first, creates the 5 slots, and
    updates BiddingAutomationConfig for recurring cycles.
    """
    now = timezone.now()

    # 1. Extract and validate dates
    bidding_start = _parse_aware_datetime(data.get('bidding_start_date'), 'bidding_start_date')
    bidding_end = _parse_aware_datetime(data.get('bidding_end_date'), 'bidding_end_date')
    featured_start = _parse_aware_datetime(data.get('featured_start_date'), 'featured_start_date')
    featured_end = _parse_aware_datetime(data.get('featured_end_date'), 'featured_end_date')

    if bidding_start >= bidding_end:
        raise serializers.ValidationError({"bidding_end_date": "bidding_end_date must be after bidding_start_date."})
    if featured_start >= featured_end:
        raise serializers.ValidationError({"featured_end_date": "featured_end_date must be after featured_start_date."})

    # 2. Extract prices
    try:
        slot_1_price = Decimal(str(data.get('slot_1_min_price', '0.00')))
        slot_2_price = Decimal(str(data.get('slot_2_min_price', '0.00')))
        slot_3_price = Decimal(str(data.get('slot_3_min_price', '0.00')))
        slot_4_price = Decimal(str(data.get('slot_4_min_price', '0.00')))
        ticket_price = Decimal(str(data.get('ticket_price', '0.00')))
    except Exception:
        raise serializers.ValidationError({"detail": "Invalid numeric format for slot minimum prices or ticket price."})

    if min(slot_1_price, slot_2_price, slot_3_price, slot_4_price, ticket_price) < 0:
        raise serializers.ValidationError({"detail": "Prices cannot be negative."})

    title = data.get('title') or "Featured Slots Bidding"
    cycle_minutes = data.get('cycle_duration_minutes') or _compute_duration_minutes(bidding_start, bidding_end)
    featured_minutes = data.get('featured_duration_minutes') or _compute_duration_minutes(
        featured_start, featured_end, default_minutes=cycle_minutes
    )
    auto_renew = data.get('auto_renew', True)

    with transaction.atomic():
        # Clean up any expired ACTIVE sessions before checking conflict
        existing_active = list(
            BiddingSession.objects.select_for_update()
            .filter(status=BiddingSession.SessionStatus.ACTIVE)
        )
        for existing in existing_active:
            if existing.bidding_end_date <= now:
                _finalize_bidding_session_locked(existing)
            else:
                raise serializers.ValidationError({
                    "detail": "An active bidding session already exists. Please close or finalize the active session before creating a new one."
                })

        session = BiddingSession.objects.create(
            title=title,
            status=BiddingSession.SessionStatus.ACTIVE,
            slot_1_min_price=slot_1_price,
            slot_2_min_price=slot_2_price,
            slot_3_min_price=slot_3_price,
            slot_4_min_price=slot_4_price,
            ticket_price=ticket_price,
            bidding_start_date=bidding_start,
            bidding_end_date=bidding_end,
            featured_start_date=featured_start,
            featured_end_date=featured_end,
            auto_generated=False,
            cycle_duration_minutes=cycle_minutes,
            created_by=admin_user if admin_user and getattr(admin_user, 'is_authenticated', False) else None
        )
        _create_slots_for_session(session)

        config = _sync_config_from_session_values(
            title=title,
            slot_1_price=slot_1_price,
            slot_2_price=slot_2_price,
            slot_3_price=slot_3_price,
            slot_4_price=slot_4_price,
            ticket_price=ticket_price,
            cycle_minutes=cycle_minutes,
            featured_minutes=featured_minutes,
            is_enabled=True,
            auto_renew=bool(auto_renew),
            admin_user=admin_user,
        )
        _sync_bidding_rollover_cache(session, config)

    return session


def list_dashboard_bidding_sessions(
    status_filter: Optional[str] = None,
    search: Optional[str] = None,
    ordering: Optional[str] = None
) -> QuerySet[BiddingSession]:
    """
    Returns filtered and sorted queryset of bidding sessions for admin dashboard.
    Ensures any expired active session is rolled over first.
    """
    ensure_bidding_cycle_up_to_date()

    queryset = BiddingSession.objects.prefetch_related(
        'slots',
        'slots__winning_coach',
        'slots__winning_coach__user',
        'slots__winning_coach__user__profile',
        'slots__winning_ticket'
    ).select_related('created_by').all()

    if status_filter:
        queryset = queryset.filter(status__iexact=status_filter)

    if search:
        queryset = queryset.filter(
            Q(title__icontains=search) |
            Q(id__icontains=search)
        )

    valid_orderings = [
        'bidding_start_date', '-bidding_start_date',
        'created_at', '-created_at',
        'status', '-status'
    ]
    if ordering and ordering in valid_orderings:
        queryset = queryset.order_by(ordering)
    else:
        queryset = queryset.order_by('-created_at')

    return queryset


def get_dashboard_bidding_session_detail(session_id: uuid.UUID) -> BiddingSession:
    """
    Retrieves full details of a specific BiddingSession.
    """
    session = BiddingSession.objects.prefetch_related(
        'slots',
        'slots__winning_coach',
        'slots__winning_coach__user',
        'slots__winning_coach__user__profile',
        'slots__winning_ticket'
    ).select_related('created_by').filter(id=session_id).first()

    if not session:
        raise serializers.ValidationError({"detail": "Bidding session not found."})

    return session


def get_active_dashboard_bidding_session() -> Optional[BiddingSession]:
    """
    Retrieves the currently ACTIVE BiddingSession for admin dashboard (rolling over expired
    cycles automatically first), or None if no active session exists.
    """
    ensure_bidding_cycle_up_to_date()

    return BiddingSession.objects.prefetch_related(
        'slots',
        'slots__winning_coach',
        'slots__winning_coach__user',
        'slots__winning_coach__user__profile',
        'slots__winning_ticket',
        'slots__bids',
        'bids',
        'lottery_tickets'
    ).select_related('created_by').filter(
        status=BiddingSession.SessionStatus.ACTIVE
    ).first()


def list_bidders_for_slot(session_id: uuid.UUID, slot_number: int) -> List[Dict[str, Any]]:
    """
    Returns list of all coaches who placed bids on a specific slot (1 to 4),
    ordered from highest bid to lowest.
    """
    slot = BiddingSlot.objects.filter(
        bidding_session_id=session_id,
        slot_number=slot_number
    ).select_related('bidding_session').first()

    if not slot:
        raise serializers.ValidationError({"detail": f"Slot #{slot_number} not found for this bidding session."})

    if slot.slot_type == BiddingSlot.SlotType.LOTTERY:
        raise serializers.ValidationError({"detail": "Slot 5 is a lottery slot. Use lottery tickets endpoint to view participants."})

    bids = CoachBid.objects.filter(
        bidding_session_id=session_id,
        slot=slot
    ).select_related(
        'coach',
        'coach__user',
        'coach__user__profile'
    ).order_by('-amount', 'updated_at')

    results = []
    for bid in bids:
        coach = bid.coach
        user = coach.user if hasattr(coach, 'user') else None
        profile = getattr(user, 'profile', None) if user else None
        results.append({
            "bid_id": str(bid.id),
            "amount": f"{bid.amount:.2f}",
            "status": bid.status,
            "created_at": bid.created_at,
            "updated_at": bid.updated_at,
            "coach": {
                "id": str(coach.id),
                "user_id": str(user.id) if user else None,
                "name": coach.name or (profile.full_name if profile else "Coach"),
                "email": user.email if user else None,
                "avatar": build_absolute_avatar_url(coach.avatar or (profile.avatar if profile else None)),
                "rating": f"{coach.rating:.2f}" if coach.rating is not None else "0.00",
                "verified": coach.verified
            }
        })

    return results


def list_lottery_tickets_for_session(session_id: uuid.UUID) -> Dict[str, Any]:
    """
    Returns summary and list of all lottery tickets purchased for Slot 5 in a session.
    """
    session = BiddingSession.objects.filter(id=session_id).first()
    if not session:
        raise serializers.ValidationError({"detail": "Bidding session not found."})

    tickets = BiddingLotteryTicket.objects.filter(
        bidding_session_id=session_id
    ).select_related(
        'coach',
        'coach__user',
        'coach__user__profile',
        'purchase'
    ).order_by('-created_at')

    total_tickets = tickets.count()
    total_revenue = Decimal(total_tickets) * session.ticket_price

    coach_stats: Dict[str, Dict[str, Any]] = {}
    ticket_list = []

    for tkt in tickets:
        coach = tkt.coach
        c_id = str(coach.id)
        user = coach.user if hasattr(coach, 'user') else None
        profile = getattr(user, 'profile', None) if user else None
        c_name = coach.name or (profile.full_name if profile else "Coach")

        if c_id not in coach_stats:
            coach_stats[c_id] = {
                "coach_id": c_id,
                "name": c_name,
                "email": user.email if user else None,
                "ticket_count": 0,
                "total_spent": "0.00",
                "is_winner": False
            }

        coach_stats[c_id]["ticket_count"] += 1
        coach_stats[c_id]["total_spent"] = f"{(Decimal(coach_stats[c_id]['ticket_count']) * session.ticket_price):.2f}"
        if tkt.is_winner:
            coach_stats[c_id]["is_winner"] = True

        ticket_list.append({
            "ticket_id": str(tkt.id),
            "ticket_number": tkt.ticket_number,
            "purchase_price": f"{tkt.purchase_price:.2f}",
            "is_winner": tkt.is_winner,
            "created_at": tkt.created_at,
            "coach": {
                "id": c_id,
                "name": c_name,
                "email": user.email if user else None
            }
        })

    return {
        "bidding_session_id": str(session.id),
        "ticket_price": f"{session.ticket_price:.2f}",
        "total_tickets_sold": total_tickets,
        "total_revenue": f"{total_revenue:.2f}",
        "purchasers_summary": list(coach_stats.values()),
        "tickets": ticket_list
    }


def finalize_bidding_session(session_id: uuid.UUID) -> BiddingSession:
    """
    Finalizes a bidding session manually:
    - Selects top bidders for Slots 1 to 4.
    - Randomly draws a winning ticket for Slot 5 (Lottery).
    - Updates winning coaches, winning bid amounts, and marks session as CLOSED.
    """
    with transaction.atomic():
        session = BiddingSession.objects.select_for_update().filter(id=session_id).first()
        if not session:
            raise serializers.ValidationError({"detail": "Bidding session not found."})

        if session.is_finalized:
            raise serializers.ValidationError({"detail": "This bidding session is already finalized."})

        _finalize_bidding_session_locked(session)
        invalidate_bidding_rollover_cache()

    return session


def update_bidding_session(session_id: uuid.UUID, data: Dict[str, Any], admin_user=None) -> BiddingSession:
    """
    Updates an existing BiddingSession, synchronizes slot minimum prices,
    and updates BiddingAutomationConfig when active/configured.
    """
    with transaction.atomic():
        session = BiddingSession.objects.select_for_update().filter(id=session_id).first()
        if not session:
            raise serializers.ValidationError({"detail": "Bidding session not found."})

        if session.is_finalized:
            raise serializers.ValidationError({"detail": "Cannot update a finalized bidding session."})

        new_status = data.get('status')
        if new_status == BiddingSession.SessionStatus.ACTIVE and session.status != BiddingSession.SessionStatus.ACTIVE:
            other_active = BiddingSession.objects.filter(
                status=BiddingSession.SessionStatus.ACTIVE
            ).exclude(id=session.id).first()
            if other_active:
                raise serializers.ValidationError({
                    "status": "An active bidding session already exists. Please close or finalize it before activating this session."
                })

        bidding_start = _parse_aware_datetime(
            data.get('bidding_start_date', session.bidding_start_date), 'bidding_start_date'
        )
        bidding_end = _parse_aware_datetime(
            data.get('bidding_end_date', session.bidding_end_date), 'bidding_end_date'
        )
        featured_start = _parse_aware_datetime(
            data.get('featured_start_date', session.featured_start_date), 'featured_start_date'
        )
        featured_end = _parse_aware_datetime(
            data.get('featured_end_date', session.featured_end_date), 'featured_end_date'
        )

        if bidding_start >= bidding_end:
            raise serializers.ValidationError({"bidding_end_date": "bidding_end_date must be after bidding_start_date."})
        if featured_start >= featured_end:
            raise serializers.ValidationError({"featured_end_date": "featured_end_date must be after featured_start_date."})

        for field in [
            'title', 'status',
            'slot_1_min_price', 'slot_2_min_price', 'slot_3_min_price', 'slot_4_min_price',
            'ticket_price',
            'cycle_duration_minutes',
        ]:
            if field in data:
                setattr(session, field, data[field])

        session.bidding_start_date = bidding_start
        session.bidding_end_date = bidding_end
        session.featured_start_date = featured_start
        session.featured_end_date = featured_end

        if 'cycle_duration_minutes' not in data:
            session.cycle_duration_minutes = _compute_duration_minutes(bidding_start, bidding_end)

        session.save()
        _sync_slot_prices(session)

        # Keep automation config synchronized for active session or explicit automation params
        has_automation_fields = any(
            k in data for k in ('auto_renew', 'cycle_duration_minutes', 'featured_duration_minutes')
        )
        if session.status == BiddingSession.SessionStatus.ACTIVE or has_automation_fields:
            cycle_minutes = data.get('cycle_duration_minutes') or session.cycle_duration_minutes or _compute_duration_minutes(
                bidding_start, bidding_end
            )
            featured_minutes = data.get('featured_duration_minutes') or _compute_duration_minutes(
                featured_start, featured_end, default_minutes=cycle_minutes
            )
            _sync_config_from_session_values(
                title=session.title,
                slot_1_price=session.slot_1_min_price,
                slot_2_price=session.slot_2_min_price,
                slot_3_price=session.slot_3_min_price,
                slot_4_price=session.slot_4_min_price,
                ticket_price=session.ticket_price,
                cycle_minutes=cycle_minutes,
                featured_minutes=featured_minutes,
                is_enabled=True if session.status == BiddingSession.SessionStatus.ACTIVE else None,
                auto_renew=data.get('auto_renew'),
                admin_user=admin_user,
            )

        invalidate_bidding_rollover_cache()

    return get_dashboard_bidding_session_detail(session_id=session.id)
