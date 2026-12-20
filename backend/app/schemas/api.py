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
        "praise_draft",
        "praise_created",
        "praise_cancelled",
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
    dish: str | None
    incident_date: Date
    priority: str
    status: str
    admin_note: str | None
    others_reporting: int = 0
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


# --- Issues and the kitchen ---


class IssueOut(BaseModel):
    complaint_ids: list[int]
    unanswered_ids: list[int]
    people: int
    unanswered_people: int
    category: str
    meal_type: str | None
    dish: str | None
    incident_date: Date
    priority: str
    is_open: bool
    can_resolve: bool
    quotes: list[str]
    last_note: str | None
    is_demo: bool

    @classmethod
    def from_issue(cls, issue, **extra) -> "IssueOut":
        c = issue.first
        return cls(
            complaint_ids=[c.id for c in issue.complaints],
            unanswered_ids=[c.id for c in issue.unanswered],
            people=issue.people,
            unanswered_people=len({c.session_id for c in issue.unanswered}),
            category=c.category,
            meal_type=c.meal_type,
            dish=c.dish,
            incident_date=c.incident_date,
            priority="high" if issue.is_high else "normal",
            is_open=issue.is_open,
            can_resolve=issue.is_open
            and all(
                c.status == ComplaintStatus.RESOLVED
                or ComplaintStatus.RESOLVED in ALLOWED_TRANSITIONS[c.status]
                for c in issue.complaints
            ),
            quotes=issue.quotes,
            last_note=issue.last_note,
            is_demo=issue.is_demo,
            **extra,
        )


class AlertOut(ORMModel):
    incident_date: Date
    meal_type: MealType
    people: int
    dishes: list[str]
    quotes: list[str]


class DishCount(BaseModel):
    dish: str
    complaints: int
    days: int


class LikedDish(BaseModel):
    dish: str
    times: int


class IssuesResponse(BaseModel):
    alerts: list[AlertOut]
    issues: list[IssueOut]
    top_dishes: list[DishCount]
    liked_dishes: list[LikedDish]


class BriefingIssue(IssueOut):
    spoken: str


class BriefingPraise(BaseModel):
    """All the good news in one go, read out before any complaint."""

    ids: list[int]
    people: int
    dishes: list[str]
    quotes: list[str]
    spoken: str


class PraiseHeard(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=500)


class Briefing(BaseModel):
    opening: str
    praise: BriefingPraise | None
    issues: list[BriefingIssue]
    not_read: int  # waiting issues beyond the ones in this briefing
    alerts: list[AlertOut]


class IssueReply(BaseModel):
    complaint_ids: list[int] = Field(min_length=1, max_length=500)
    note: str | None = Field(default=None, min_length=2, max_length=500)
    status: Literal["in_progress", "resolved"]


class HeardText(BaseModel):
    text: NonEmptyText = Field(max_length=1000)


class HeardIntent(BaseModel):
    intent: Literal["yes", "no", "skip", "repeat", "stop", "other"]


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
