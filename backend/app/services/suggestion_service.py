from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.enums import SuggestionStatus
from app.models.tables import Suggestion
from app.services.errors import NotFound


def add_suggestion(db: Session, *, session_id: str, suggestion: str) -> Suggestion:
    """Add a suggestion to the open transaction. The caller commits."""
    row = Suggestion(session_id=session_id, suggestion=suggestion, status=SuggestionStatus.NEW)
    db.add(row)
    db.flush()
    return row


def list_suggestions(db: Session, limit: int = 500) -> list[Suggestion]:
    return list(db.scalars(select(Suggestion).order_by(Suggestion.id.desc()).limit(limit)))


def mark_reviewed(db: Session, suggestion_id: int) -> Suggestion:
    row = db.get(Suggestion, suggestion_id)
    if row is None:
        raise NotFound("That suggestion does not exist.")
    row.status = SuggestionStatus.REVIEWED
    db.commit()
    return row


def count_suggestions(db: Session) -> int:
    return db.scalar(select(func.count()).select_from(Suggestion))
