from typing import Optional
from django.db.models import QuerySet
from rest_framework.exceptions import NotFound, ValidationError
from apps.ai.models import MilestoneDay


def list_milestone_days() -> QuerySet[MilestoneDay]:
    """
    Retrieve all configured milestone days ordered by day ascending.
    """
    return MilestoneDay.objects.all().order_by('day')


def create_or_update_milestone_day(day: int, quote_text: str) -> MilestoneDay:
    """
    Create or update a milestone quote for a specific day.
    """
    if day < 0:
        raise ValidationError({"day": "Milestone day must be a non-negative integer."})
    if not quote_text or not quote_text.strip():
        raise ValidationError({"quote": "Quote text cannot be empty."})

    milestone, _ = MilestoneDay.objects.update_or_create(
        day=day,
        defaults={'quote': quote_text.strip()}
    )
    return milestone


def delete_milestone_day(milestone_id: str) -> None:
    """
    Delete a milestone day quote by its UUID.
    """
    try:
        milestone = MilestoneDay.objects.get(id=milestone_id)
        milestone.delete()
    except MilestoneDay.DoesNotExist:
        raise NotFound(detail=f"Milestone day with id '{milestone_id}' not found.")


def get_milestone_by_day(day: int) -> Optional[MilestoneDay]:
    """
    Retrieve milestone quote by day number.
    """
    return MilestoneDay.objects.filter(day=day).first()
