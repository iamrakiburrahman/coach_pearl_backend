import datetime
from typing import Optional
from django.db.models import QuerySet
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError
from apps.ai.models import DailyWisdomQuote


def list_daily_wisdom_quotes() -> QuerySet[DailyWisdomQuote]:
    """
    Retrieve all daily wisdom quotes ordered by date descending.
    """
    return DailyWisdomQuote.objects.all().order_by('-date')


def create_or_update_daily_wisdom_quote(quote_date: datetime.date, quote_text: str) -> DailyWisdomQuote:
    """
    Create or update a daily wisdom quote for a specific date.
    """
    if not quote_text or not quote_text.strip():
        raise ValidationError({"quote": "Quote text cannot be empty."})

    wisdom, _ = DailyWisdomQuote.objects.update_or_create(
        date=quote_date,
        defaults={'quote': quote_text.strip()}
    )
    return wisdom


def delete_daily_wisdom_quote(quote_id: str) -> None:
    """
    Delete a daily wisdom quote by its UUID.
    """
    try:
        quote = DailyWisdomQuote.objects.get(id=quote_id)
        quote.delete()
    except DailyWisdomQuote.DoesNotExist:
        raise NotFound(detail=f"Daily wisdom quote with id '{quote_id}' not found.")


def get_daily_wisdom_for_date(target_date: Optional[datetime.date] = None) -> Optional[DailyWisdomQuote]:
    """
    Get the quote configured for a given date (defaults to today).
    """
    if target_date is None:
        target_date = timezone.now().date()
    return DailyWisdomQuote.objects.filter(date=target_date).first()
