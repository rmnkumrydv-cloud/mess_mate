"""The five tools, described twice on purpose.

TOOL_DEFINITIONS is what the model reads. The Pydantic classes are what the backend
enforces. The model's arguments are untrusted input, so they always go through the
second one, even when the provider says it has checked them against the first.
"""

from datetime import date as Date

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.config import days_from_today, local_today
from app.models.enums import ComplaintCategory, MealType

# Complaints in these categories make no sense without knowing the meal.
MEAL_REQUIRED = {
    ComplaintCategory.FOOD_QUALITY,
    ComplaintCategory.CONTAMINATION,
    ComplaintCategory.QUANTITY,
}
OLDEST_COMPLAINT_DAYS = 30


class ToolArgs(BaseModel):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    @model_validator(mode="before")
    @classmethod
    def blank_means_missing(cls, values):
        """Models send "", "null" or "none" when they have no value."""
        if not isinstance(values, dict):
            raise ValueError("Arguments must be a JSON object.")
        blanks = {"", "null", "none", "unknown", "n/a"}
        return {
            k: None if isinstance(v, str) and v.strip().lower() in blanks else v
            for k, v in values.items()
        }


class GetTodayMenuArgs(ToolArgs):
    meal_type: MealType | None = None
    date: Date | None = None


class CreateComplaintArgs(ToolArgs):
    category: ComplaintCategory
    description: str = Field(min_length=3, max_length=500)
    meal_type: MealType | None = None
    dish: str | None = Field(default=None, max_length=80)
    incident_date: Date = Field(default_factory=local_today)

    @field_validator("incident_date", mode="before")
    @classmethod
    def default_to_today(cls, value):
        return local_today() if value is None else value

    @field_validator("description")
    @classmethod
    def must_have_words(cls, value: str) -> str:
        if not any(ch.isalpha() for ch in value):
            raise ValueError("Describe the problem in words.")
        return value

    @field_validator("incident_date")
    @classmethod
    def must_be_recent(cls, value: Date) -> Date:
        if value > local_today():
            raise ValueError("The incident date cannot be in the future.")
        if value < days_from_today(-OLDEST_COMPLAINT_DAYS):
            raise ValueError("The incident date must be within the last 30 days.")
        return value


class GetComplaintStatusArgs(ToolArgs):
    ticket_code: str = Field(min_length=4, max_length=60)


class SubmitSuggestionArgs(ToolArgs):
    suggestion: str = Field(min_length=3, max_length=500)


class SendPraiseArgs(ToolArgs):
    words: str = Field(min_length=3, max_length=300)
    dish: str | None = Field(default=None, max_length=80)
    meal_type: MealType | None = None


def _function(name: str, description: str, properties: dict, required: list[str]) -> dict:
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": properties,
                "required": required,
            },
        },
    }


_MEAL = {"type": ["string", "null"], "enum": [*(m.value for m in MealType), None]}
_DATE = {"type": ["string", "null"], "description": "YYYY-MM-DD. Null means today."}

TOOL_DEFINITIONS = [
    _function(
        "get_today_menu",
        "Read the saved mess menu for a date. Use for every menu question.",
        {"meal_type": {**_MEAL, "description": "Null for all meals."}, "date": _DATE},
        [],
    ),
    _function(
        "create_complaint",
        "Prepare a complaint once you know the problem. This does not submit it: the app "
        "reads it back and submits only after the student says yes. Call it again with "
        "corrected values if the student changes something.",
        {
            "category": {
                "type": "string",
                "enum": [c.value for c in ComplaintCategory],
                "description": "contamination = foreign object, insect, spoiled food or "
                "illness. hygiene = dirty plates, kitchen, staff or hall.",
            },
            "description": {
                "type": "string",
                "description": "One sentence, in the student's language, using only facts "
                "the student gave.",
            },
            "meal_type": {**_MEAL, "description": "Only if the student said it. Else null."},
            "dish": {
                "type": ["string", "null"],
                "description": "The exact name from the dish list if the student named that "
                "dish in any language (दाल is Dal tadka). Else null.",
            },
            "incident_date": _DATE,
        },
        ["category", "description"],
    ),
    _function(
        "get_complaint_status",
        "Look up a complaint by ticket ID.",
        {"ticket_code": {"type": "string", "description": "For example MM-4K7R2X."}},
        ["ticket_code"],
    ),
    _function(
        "submit_suggestion",
        "Prepare a suggestion for the mess committee. This does not submit it: the app "
        "reads it back and submits only after the student says yes.",
        {"suggestion": {"type": "string", "description": "In the student's language."}},
        ["suggestion"],
    ),
    _function(
        "send_praise",
        "Prepare thanks for the kitchen when the student liked the food. This does not send "
        "it: the app reads it back and sends only after the student says yes.",
        {
            "words": {
                "type": "string",
                "description": "What they liked, close to their own words and in their language.",
            },
            "dish": {
                "type": ["string", "null"],
                "description": "The exact name from the dish list if they named one. Else null.",
            },
            "meal_type": {**_MEAL, "description": "Only if the student said it. Else null."},
        },
        ["words"],
    ),
]
