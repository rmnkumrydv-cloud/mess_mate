"""The only values these columns may hold. Also used to build the LLM tool schemas."""

from enum import StrEnum


class MealType(StrEnum):
    BREAKFAST = "breakfast"
    LUNCH = "lunch"
    DINNER = "dinner"


class ComplaintCategory(StrEnum):
    FOOD_QUALITY = "food_quality"
    CONTAMINATION = "contamination"
    HYGIENE = "hygiene"
    QUANTITY = "quantity"
    TIMING = "timing"
    STAFF_BEHAVIOUR = "staff_behaviour"
    OTHER = "other"


class Priority(StrEnum):
    NORMAL = "normal"
    HIGH = "high"


class ComplaintStatus(StrEnum):
    NEW = "new"
    ACKNOWLEDGED = "acknowledged"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"


class SuggestionStatus(StrEnum):
    NEW = "new"
    REVIEWED = "reviewed"


class DraftKind(StrEnum):
    COMPLAINT = "complaint"
    SUGGESTION = "suggestion"
    PRAISE = "praise"


class DraftState(StrEnum):
    PENDING = "pending"
    COMMITTED = "committed"
    CANCELLED = "cancelled"
    REPLACED = "replaced"
