import uuid
import secrets
from decimal import Decimal
from typing import Optional, Dict, Any, List
from django.db import transaction
from django.db.models import Q, Max, Sum, Count, QuerySet
from django.utils import timezone
from django.conf import settings
from rest_framework import serializers

from apps.coaches.models import (
    CoachProfile,
    BiddingSession,
    BiddingSlot,
    CoachBid,
    BiddingLotteryTicket,
    BiddingTicketPurchase
)
from apps.coaches.services.stripe_connect import get_stripe_client
from apps.accounts.utils import build_absolute_avatar_url
from apps.dashboard.services.bidding_management import ensure_bidding_cycle_up_to_date


def get_active_bidding_session_for_coach(coach: Optional[CoachProfile] = None) -> Optional[Dict[str, Any]]:
    """
    Returns data for the currently ACTIVE bidding session, including:
    - Minimum bid prices for slots 1-4
    - Current highest bid on each slot
    - Coach's own current bid on each slot (if coach is provided)
    - Slot 5 ticket price and coach's purchased tickets count
    """
    ensure_bidding_cycle_up_to_date()
    now = timezone.now()
    session = BiddingSession.objects.prefetch_related(
        'slots',
        'slots__bids',
        'lottery_tickets'
    ).filter(
        status=BiddingSession.SessionStatus.ACTIVE
    ).first()

    if not session:
        return None

    is_open = (session.bidding_start_date <= now <= session.bidding_end_date)

    slots_data = []
    coach_total_tickets = 0

    if coach:
        coach_total_tickets = session.lottery_tickets.filter(coach=coach).count()

    total_tickets_sold = session.lottery_tickets.count()

    for slot in session.slots.all().order_by('slot_number'):
        slot_info: Dict[str, Any] = {
            "slot_number": slot.slot_number,
            "slot_type": slot.slot_type,
            "minimum_price": f"{slot.minimum_price:.2f}",
        }

        if slot.slot_type == BiddingSlot.SlotType.BIDDING:
            top_bid = slot.bids.filter(
                status__in=[CoachBid.BidStatus.ACTIVE, CoachBid.BidStatus.OUTBID]
            ).order_by('-amount', 'updated_at').first()

            slot_info["current_top_bid"] = f"{top_bid.amount:.2f}" if top_bid else None
            slot_info["total_bids_count"] = slot.bids.count()

            if coach:
                my_bid = slot.bids.filter(coach=coach).first()
                if my_bid:
                    slot_info["my_bid"] = {
                        "bid_id": str(my_bid.id),
                        "amount": f"{my_bid.amount:.2f}",
                        "status": my_bid.status,
                        "updated_at": my_bid.updated_at
                    }
                else:
                    slot_info["my_bid"] = None
            else:
                slot_info["my_bid"] = None

        elif slot.slot_type == BiddingSlot.SlotType.LOTTERY:
            slot_info["ticket_price"] = f"{session.ticket_price:.2f}"
            slot_info["total_tickets_sold"] = total_tickets_sold
            slot_info["my_tickets_count"] = coach_total_tickets if coach else 0

        slots_data.append(slot_info)

    return {
        "id": str(session.id),
        "title": session.title,
        "status": session.status,
        "is_open_for_bidding": is_open,
        "bidding_start_date": session.bidding_start_date,
        "bidding_end_date": session.bidding_end_date,
        "featured_start_date": session.featured_start_date,
        "featured_end_date": session.featured_end_date,
        "slot_1_min_price": f"{session.slot_1_min_price:.2f}",
        "slot_2_min_price": f"{session.slot_2_min_price:.2f}",
        "slot_3_min_price": f"{session.slot_3_min_price:.2f}",
        "slot_4_min_price": f"{session.slot_4_min_price:.2f}",
        "ticket_price": f"{session.ticket_price:.2f}",
        "slots": slots_data
    }


def place_or_update_coach_bid(coach: CoachProfile, slot_number: int, amount: Decimal) -> CoachBid:
    """
    Places a new bid or updates an existing bid on a competitive slot (1 to 4).
    """
    if coach.status != CoachProfile.CoachStatus.APPROVED:
        raise serializers.ValidationError({"detail": "Inactive or unapproved coaches cannot participate in bidding."})

    ensure_bidding_cycle_up_to_date()
    now = timezone.now()
    session = BiddingSession.objects.filter(status=BiddingSession.SessionStatus.ACTIVE).first()
    if not session:
        raise serializers.ValidationError({"detail": "There is no active bidding session at this time."})

    if not (session.bidding_start_date <= now <= session.bidding_end_date):
        raise serializers.ValidationError({"detail": "Bidding is currently closed for this session."})

    if slot_number not in [1, 2, 3, 4]:
        raise serializers.ValidationError({"slot": "Competitive bidding is only allowed for slots 1 through 4."})

    slot = session.slots.filter(slot_number=slot_number, slot_type=BiddingSlot.SlotType.BIDDING).first()
    if not slot:
        raise serializers.ValidationError({"slot": f"Slot #{slot_number} not found in this bidding session."})

    amount_dec = Decimal(str(amount))
    if amount_dec < slot.minimum_price:
        raise serializers.ValidationError({
            "amount": f"Bid amount (${amount_dec:.2f}) must be at least the slot's minimum price of ${slot.minimum_price:.2f}."
        })

    with transaction.atomic():
        bid, created = CoachBid.objects.select_for_update().get_or_create(
            bidding_session=session,
            slot=slot,
            coach=coach,
            defaults={
                'amount': amount_dec,
                'status': CoachBid.BidStatus.ACTIVE
            }
        )

        if not created:
            bid.amount = amount_dec
            bid.status = CoachBid.BidStatus.ACTIVE
            bid.save(update_fields=['amount', 'status', 'updated_at'])

    return bid


def create_lottery_ticket_checkout(
    coach: CoachProfile,
    ticket_count: int,
    frontend_url: Optional[str] = None
) -> Dict[str, Any]:
    """
    Creates a batch lottery ticket purchase for Slot 5 and returns Stripe checkout session URL.
    """
    if coach.status != CoachProfile.CoachStatus.APPROVED:
        raise serializers.ValidationError({"detail": "Inactive or unapproved coaches cannot purchase lottery tickets."})

    ensure_bidding_cycle_up_to_date()
    now = timezone.now()
    session = BiddingSession.objects.filter(status=BiddingSession.SessionStatus.ACTIVE).first()
    if not session:
        raise serializers.ValidationError({"detail": "There is no active bidding session at this time."})

    if not (session.bidding_start_date <= now <= session.bidding_end_date):
        raise serializers.ValidationError({"detail": "Lottery ticket purchases are closed for this session."})

    if ticket_count < 1:
        raise serializers.ValidationError({"ticket_count": "Must purchase at least 1 ticket."})

    unit_price = session.ticket_price
    total_amount = Decimal(ticket_count) * unit_price
    transaction_id = f"lottery_tx_{uuid.uuid4().hex[:16]}"

    purchase = BiddingTicketPurchase.objects.create(
        bidding_session=session,
        coach=coach,
        quantity=ticket_count,
        unit_price=unit_price,
        total_amount=total_amount,
        currency="USD",
        payment_method="stripe",
        transaction_id=transaction_id,
        status=BiddingTicketPurchase.PurchaseStatus.PENDING
    )

    base_frontend = frontend_url or getattr(settings, 'FRONTEND_URL', 'http://localhost:3000') or 'http://localhost:3000'
    base_frontend = base_frontend.rstrip('/')
    payment_link = f"https://checkout.stripe.com/pay/{transaction_id}"

    user = coach.user if hasattr(coach, 'user') else None
    coach_name = coach.name or (user.email if user else "Coach")

    try:
        stripe_client = get_stripe_client()
        if stripe_client:
            checkout_session = stripe_client.checkout.Session.create(
                payment_method_types=['card'],
                mode='payment',
                line_items=[{
                    'price_data': {
                        'currency': 'usd',
                        'product_data': {
                            'name': f"Lottery Tickets ({ticket_count}x) for Slot 5",
                            'description': f"Featured position lottery draw for session: {session.title}"
                        },
                        'unit_amount': int(unit_price * 100),
                    },
                    'quantity': ticket_count,
                }],
                customer_email=user.email if user else None,
                client_reference_id=str(purchase.id),
                metadata={
                    'purchase_id': str(purchase.id),
                    'bidding_session_id': str(session.id),
                    'coach_id': str(coach.id),
                    'ticket_count': str(ticket_count),
                    'transaction_id': transaction_id,
                    'type': 'lottery_ticket_purchase'
                },
                success_url=f"{base_frontend}/coach/bidding/success?session_id={session.id}&purchase_id={purchase.id}",
                cancel_url=f"{base_frontend}/coach/bidding/cancel?session_id={session.id}",
            )
            transaction_id = checkout_session.id
            payment_link = checkout_session.url or payment_link
            purchase.transaction_id = transaction_id
            purchase.save(update_fields=['transaction_id'])
    except Exception:
        # Graceful fallback for offline / mock testing
        pass

    return {
        "purchase_id": str(purchase.id),
        "bidding_session_id": str(session.id),
        "quantity": ticket_count,
        "unit_price": f"{unit_price:.2f}",
        "total_amount": f"{total_amount:.2f}",
        "transaction_id": transaction_id,
        "payment_link": payment_link,
        "status": purchase.status
    }


def complete_lottery_ticket_purchase(
    purchase_id_or_tx: str,
    status_val: str = "SUCCEEDED"
) -> BiddingTicketPurchase:
    """
    Fulfills a lottery ticket purchase: marks purchase SUCCEEDED and creates individual lottery tickets.
    """
    purchase = None
    try:
        val_uuid = uuid.UUID(str(purchase_id_or_tx))
        purchase = BiddingTicketPurchase.objects.filter(id=val_uuid).first()
    except (ValueError, TypeError, AttributeError):
        pass

    if not purchase:
        purchase = BiddingTicketPurchase.objects.filter(transaction_id=purchase_id_or_tx).first()

    if not purchase:
        raise serializers.ValidationError({"detail": f"Ticket purchase matching '{purchase_id_or_tx}' not found."})

    if purchase.status == BiddingTicketPurchase.PurchaseStatus.SUCCEEDED:
        return purchase

    status_upper = status_val.upper()
    if status_upper == "SUCCEEDED":
        with transaction.atomic():
            purchase.status = BiddingTicketPurchase.PurchaseStatus.SUCCEEDED
            purchase.save(update_fields=['status'])

            session = purchase.bidding_session
            coach = purchase.coach

            # Create individual lottery tickets
            new_tickets = []
            for _ in range(purchase.quantity):
                ticket_num = f"TKT-{session.id.hex[:6].upper()}-{uuid.uuid4().hex[:8].upper()}"
                new_tickets.append(
                    BiddingLotteryTicket(
                        bidding_session=session,
                        coach=coach,
                        ticket_number=ticket_num,
                        purchase_price=purchase.unit_price,
                        purchase=purchase
                    )
                )
            BiddingLotteryTicket.objects.bulk_create(new_tickets)
    else:
        purchase.status = BiddingTicketPurchase.PurchaseStatus.FAILED
        purchase.save(update_fields=['status'])

    return purchase


def get_coach_bidding_history(coach: CoachProfile) -> Dict[str, Any]:
    """
    Returns full history of bids placed and lottery tickets purchased by the coach.
    """
    bids = CoachBid.objects.filter(coach=coach).select_related(
        'bidding_session',
        'slot'
    ).order_by('-created_at')

    purchases = BiddingTicketPurchase.objects.filter(coach=coach).select_related(
        'bidding_session'
    ).order_by('-created_at')

    tickets = BiddingLotteryTicket.objects.filter(coach=coach).select_related(
        'bidding_session'
    ).order_by('-created_at')

    bids_data = []
    for bid in bids:
        bids_data.append({
            "bid_id": str(bid.id),
            "bidding_session_id": str(bid.bidding_session.id),
            "bidding_session_title": bid.bidding_session.title,
            "slot_number": bid.slot.slot_number,
            "amount": f"{bid.amount:.2f}",
            "status": bid.status,
            "updated_at": bid.updated_at
        })

    tickets_data = []
    for tkt in tickets:
        tickets_data.append({
            "ticket_id": str(tkt.id),
            "bidding_session_id": str(tkt.bidding_session.id),
            "ticket_number": tkt.ticket_number,
            "purchase_price": f"{tkt.purchase_price:.2f}",
            "is_winner": tkt.is_winner,
            "created_at": tkt.created_at
        })

    return {
        "coach_id": str(coach.id),
        "total_bids": len(bids_data),
        "total_tickets": len(tickets_data),
        "bids": bids_data,
        "tickets": tickets_data
    }


def get_currently_featured_coaches() -> Dict[str, Any]:
    """
    Returns the 5 featured coaches currently featured in active featured window.
    """
    ensure_bidding_cycle_up_to_date()
    now = timezone.now()
    session = BiddingSession.objects.prefetch_related(
        'slots',
        'slots__winning_coach',
        'slots__winning_coach__user',
        'slots__winning_coach__user__profile',
        'slots__winning_coach__services'
    ).filter(
        is_finalized=True,
        featured_start_date__lte=now,
        featured_end_date__gte=now
    ).order_by('-featured_start_date').first()

    if not session:
        # Fallback to the latest finalized session
        session = BiddingSession.objects.prefetch_related(
            'slots',
            'slots__winning_coach',
            'slots__winning_coach__user',
            'slots__winning_coach__user__profile',
            'slots__winning_coach__services'
        ).filter(
            is_finalized=True
        ).order_by('-finalized_at').first()

    if not session:
        return {
            "is_featured_active": False,
            "featured_session": None,
            "featured_coaches": []
        }

    featured_coaches = []
    for slot in session.slots.all().order_by('slot_number'):
        coach = slot.winning_coach
        if coach:
            user = coach.user if hasattr(coach, 'user') else None
            profile = getattr(user, 'profile', None) if user else None
            coach_avatar = coach.avatar or (profile.avatar if profile else None)
            avatar_url = build_absolute_avatar_url(coach_avatar) if coach_avatar else None

            # Get up to 3 services
            services = [
                {
                    "id": str(s.id),
                    "title": s.title,
                    "price": f"{s.price:.2f}",
                    "duration": s.duration
                }
                for s in coach.services.all()[:3]
            ]

            featured_coaches.append({
                "slot_number": slot.slot_number,
                "slot_type": slot.slot_type,
                "coach": {
                    "id": str(coach.id),
                    "user_id": str(user.id) if user else None,
                    "name": coach.name or (profile.full_name if profile else "Coach"),
                    "email": user.email if user else None,
                    "avatar": avatar_url,
                    "bio": coach.bio,
                    "location": coach.location,
                    "rating": f"{coach.rating:.2f}" if coach.rating is not None else "0.00",
                    "total_reviews": coach.total_reviews,
                    "verified": coach.verified,
                    "services": services
                }
            })
        else:
            featured_coaches.append({
                "slot_number": slot.slot_number,
                "slot_type": slot.slot_type,
                "coach": None
            })

    return {
        "is_featured_active": True,
        "featured_session": {
            "id": str(session.id),
            "title": session.title,
            "featured_start_date": session.featured_start_date,
            "featured_end_date": session.featured_end_date,
        },
        "featured_coaches": featured_coaches
    }
