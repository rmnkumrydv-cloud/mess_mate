"""Database tables."""

from datetime import date, datetime, timezone

from sqlalchemy import (
    JSON,
    CheckConstraint,
    Date,
    DateTime,
    Index,
    String,
    Text,
    TypeDecorator,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.config import utc_now
from app.models.enums import (
    ComplaintCategory,
    ComplaintStatus,
    DraftKind,
    DraftState,
    MealType,
    Priority,
    SuggestionStatus,
)

DEMO_SESSION_PREFIX = "demo-seed"


class Base(DeclarativeBase):
    pass


class UTCDateTime(TypeDecorator):
    """SQLite drops time zones. Store UTC and put the zone back when reading."""

    impl = DateTime
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return value.astimezone(timezone.utc).replace(tzinfo=None) if value else None

    def process_result_value(self, value, dialect):
        return value.replace(tzinfo=timezone.utc) if value else None


def _one_of(column: str, enum_class) -> CheckConstraint:
    allowed = ", ".join(f"'{member.value}'" for member in enum_class)
    return CheckConstraint(f"{column} IN ({allowed})", name=f"valid_{column}")


class Menu(Base):
    __tablename__ = "menus"
    __table_args__ = (
        UniqueConstraint("menu_date", "meal_type", name="one_menu_per_meal"),
        _one_of("meal_type", MealType),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    menu_date: Mapped[date] = mapped_column(Date, index=True)
    meal_type: Mapped[str] = mapped_column(String(20))
    items: Mapped[list[str]] = mapped_column(JSON)
    is_demo: Mapped[bool] = mapped_column(default=False)
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime, default=utc_now, onupdate=utc_now
    )


class Complaint(Base):
    __tablename__ = "complaints"
    __table_args__ = (
        _one_of("category", ComplaintCategory),
        _one_of("meal_type", MealType),
        _one_of("priority", Priority),
        _one_of("status", ComplaintStatus),
        Index("ix_complaints_status_priority", "status", "priority"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    ticket_code: Mapped[str] = mapped_column(String(12), unique=True)
    session_id: Mapped[str] = mapped_column(String(64), index=True)
    category: Mapped[str] = mapped_column(String(30))
    description: Mapped[str] = mapped_column(Text)
    meal_type: Mapped[str | None] = mapped_column(String(20))
    # A dish from that day's saved menu, or nothing. Never free text.
    dish: Mapped[str | None] = mapped_column(String(80))
    incident_date: Mapped[date] = mapped_column(Date)
    priority: Mapped[str] = mapped_column(String(10))
    status: Mapped[str] = mapped_column(String(20), default=ComplaintStatus.NEW)
    admin_note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime, default=utc_now, onupdate=utc_now
    )

    @property
    def is_demo(self) -> bool:
        return self.session_id.startswith(DEMO_SESSION_PREFIX)


class Suggestion(Base):
    __tablename__ = "suggestions"
    __table_args__ = (_one_of("status", SuggestionStatus),)

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[str] = mapped_column(String(64), index=True)
    suggestion: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default=SuggestionStatus.NEW)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)

    @property
    def is_demo(self) -> bool:
        return self.session_id.startswith(DEMO_SESSION_PREFIX)


class Praise(Base):
    """Something a student liked. The kitchen hears these before any complaint."""

    __tablename__ = "praises"
    __table_args__ = (_one_of("meal_type", MealType),)

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[str] = mapped_column(String(64), index=True)
    words: Mapped[str] = mapped_column(Text)
    dish: Mapped[str | None] = mapped_column(String(80))  # from that day's menu
    meal_type: Mapped[str | None] = mapped_column(String(20))
    meal_date: Mapped[date] = mapped_column(Date)
    # Set once it has been read out, so the same thanks are not repeated every day.
    heard_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)

    @property
    def is_demo(self) -> bool:
        return self.session_id.startswith(DEMO_SESSION_PREFIX)


class Draft(Base):
    """A write the agent proposed and the student has not yet confirmed.

    This table is the confirmation rule. The LLM can only add rows here. A row
    becomes a complaint or suggestion only in draft_service.commit_draft, which
    runs only when the student's own message is a clear yes.
    """

    __tablename__ = "drafts"
    __table_args__ = (
        _one_of("kind", DraftKind),
        _one_of("state", DraftState),
        Index("ix_drafts_session_state", "session_id", "state"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[str] = mapped_column(String(64))
    kind: Mapped[str] = mapped_column(String(20))
    payload: Mapped[dict] = mapped_column(JSON)
    state: Mapped[str] = mapped_column(String(20), default=DraftState.PENDING)
    # Set on commit, so a network retry of the same "yes" returns the same record.
    confirm_message_id: Mapped[str | None] = mapped_column(String(64), index=True)
    result_id: Mapped[int | None] = mapped_column()
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)
