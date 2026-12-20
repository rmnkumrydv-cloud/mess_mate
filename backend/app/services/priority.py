"""Priority is a rule, never a model's opinion."""

from app.models.enums import ComplaintCategory, Priority
from app.services.text_match import mentions_food_safety

HIGH_PRIORITY_CATEGORIES = {ComplaintCategory.HYGIENE, ComplaintCategory.CONTAMINATION}


def assign_priority(category: str, description: str) -> Priority:
    """High for hygiene or contamination, or if the text mentions something unsafe.

    The text check matters because the LLM picks the category. If it files "there was
    an insect in the dal" under food_quality, the complaint must still be high.
    """
    if category in HIGH_PRIORITY_CATEGORIES or mentions_food_safety(description):
        return Priority.HIGH
    return Priority.NORMAL
