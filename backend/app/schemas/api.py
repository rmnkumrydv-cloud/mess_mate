"""Request and response models for the HTTP API."""

from datetime import date as Date
from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from app.models.enums import ComplaintStatus, MealType
from app.services.complaint_service import ALLOWED_TRANSITIONS

SessionId = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_-]{8,64}$")]
NonEmptyText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
MenuItem = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# --- Chat ---


class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=4000)


class ChatRequest(BaseModel):
    session_id: SessionId
    message: NonEmptyText = Field(max_length=1000)
    language: Literal["hi-IN", "en-IN"] = "en-IN"
    history: list[ChatTurn] = Field(default_factory=list, max_length=50)
    # Optional. The client reuses the same id when it retries a failed request, so a
    # repeated "yes" returns the first ticket instead of creating another.
    message_id: SessionId | None = None


class ChatAction(BaseModel):
    type: Literal[
        "menu_found",
        "menu_unavailable",
        "complaint_draft",
        "complaint_created",
        "complaint_cancelled",
        "complaint_status",
        "complaint_not_found",
        "suggestion_draft",
        "suggestion_created",
        "suggestion_cancelled",
    ]
    success: bool


class ChatResponse(BaseModel):
    reply: str
    action: ChatAction | None = None
    data: dict[str, Any] | None = None


# --- Menu ---


class MealMenu(ORMModel):
    meal_type: MealType
    items: list[str]
    is_demo: bool
    updated_at: datetime


class MenuResponse(BaseModel):
    date: Date
    available: bool
    meals: list[MealMenu]


class MenuUpdate(BaseModel):
    menu_date: Date
    meal_type: MealType
    items: list[MenuItem] = Field(max_length=30)

    @field_validator("items")
    @classmethod
    def drop_repeats(cls, items: list[str]) -> list[str]:
        seen: dict[str, str] = {}
        for item in items:
            seen.setdefault(item.casefold(), item)
        return list(seen.values())


# --- Complaints ---


class ComplaintPublic(ORMModel):
    """What anyone holding a ticket code can see. No description and no session id."""

    ticket_code: str
    category: str
    meal_type: str | None
    incident_date: Date
    priority: str
    status: str
    admin_note: str | None
    created_at: datetime
    updated_at: datetime


class ComplaintAdmin(ComplaintPublic):
    id: int
    description: str
    is_demo: bool
    allowed_statuses: list[str] = []

    @classmethod
    def from_row(cls, row) -> "ComplaintAdmin":
        result = cls.model_validate(row)
        result.allowed_statuses = [str(s) for s in ALLOWED_TRANSITIONS[row.status]]
        return result


class ComplaintUpdate(BaseModel):
    status: ComplaintStatus | None = None
    admin_note: str | None = Field(default=None, max_length=500)

    @field_validator("admin_note")
    @classmethod
    def strip_note(cls, note: str | None) -> str | None:
        return note.strip() if note is not None else None


# --- Suggestions ---


class SuggestionAdmin(ORMModel):
    id: int
    suggestion: str
    status: str
    is_demo: bool
    created_at: datetime


class SuggestionUpdate(BaseModel):
    status: Literal["reviewed"]


# --- Other ---


class Overview(BaseModel):
    total_complaints: int
    new: int
    acknowledged: int
    in_progress: int
    resolved: int
    high_priority: int
    total_suggestions: int


class Health(BaseModel):
    status: Literal["ok", "degraded"]
    database: bool
    llm_configured: bool
    admin_configured: bool
    today: Date
