"""The confirmation gate.

propose_draft  - what an LLM tool call can do: save a proposal, nothing more.
commit_draft   - what a clear "yes" from the student does: write the real record.
cancel_draft   - what a clear "no" does.
"""

from datetime import date, timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.config import get_settings, utc_now
from app.models.enums import DraftKind, DraftState
from app.models.tables import Complaint, Draft, Praise, Suggestion
from app.services import complaint_service, praise_service, suggestion_service

Record = Complaint | Suggestion | Praise
MODELS = {
    DraftKind.COMPLAINT: Complaint,
    DraftKind.SUGGESTION: Suggestion,
    DraftKind.PRAISE: Praise,
}


def get_pending(db: Session, session_id: str) -> Draft | None:
    """The draft waiting for an answer. Old drafts expire, so a "yes" said much
    later about something else cannot submit a forgotten complaint."""
    oldest = utc_now() - timedelta(minutes=get_settings().draft_ttl_minutes)
    return db.scalar(
        select(Draft)
        .where(
            Draft.session_id == session_id,
            Draft.state == DraftState.PENDING,
            Draft.created_at >= oldest,
        )
        .order_by(Draft.id.desc())
    )


def propose_draft(db: Session, session_id: str, kind: DraftKind, payload: dict) -> Draft:
    """Save a proposal. A session has one at a time, so a new one replaces the old."""
    db.execute(
        update(Draft)
        .where(Draft.session_id == session_id, Draft.state == DraftState.PENDING)
        .values(state=DraftState.REPLACED)
    )
    draft = Draft(session_id=session_id, kind=kind, payload=payload)
    db.add(draft)
    db.commit()
    return draft


def cancel_draft(db: Session, draft: Draft) -> None:
    draft.state = DraftState.CANCELLED
    db.commit()


def commit_draft(
    db: Session, draft: Draft, message_id: str | None
) -> Record | None:
    """Turn a confirmed draft into a real record, exactly once.

    The UPDATE only succeeds while the draft is still pending. If two "yes" requests
    arrive together, one changes the row and the other gets rowcount 0 and returns
    None. Claiming the draft and inserting the record share one transaction, so a
    failed insert leaves the draft pending and the student can simply try again.
    """
    claimed = db.execute(
        update(Draft)
        .where(Draft.id == draft.id, Draft.state == DraftState.PENDING)
        .values(state=DraftState.COMMITTED, confirm_message_id=message_id)
        .execution_options(synchronize_session=False)
    )
    if claimed.rowcount != 1:
        db.rollback()
        return None

    if draft.kind == DraftKind.COMPLAINT:
        record = complaint_service.add_complaint(
            db,
            session_id=draft.session_id,
            category=draft.payload["category"],
            description=draft.payload["description"],
            meal_type=draft.payload["meal_type"],
            dish=draft.payload.get("dish"),
            incident_date=date.fromisoformat(draft.payload["incident_date"]),
        )
    elif draft.kind == DraftKind.PRAISE:
        record = praise_service.add_praise(
            db,
            session_id=draft.session_id,
            words=draft.payload["words"],
            dish=draft.payload["dish"],
            meal_type=draft.payload["meal_type"],
            meal_date=date.fromisoformat(draft.payload["meal_date"]),
        )
    else:
        record = suggestion_service.add_suggestion(
            db, session_id=draft.session_id, suggestion=draft.payload["suggestion"]
        )
    db.execute(
        update(Draft)
        .where(Draft.id == draft.id)
        .values(result_id=record.id)
        .execution_options(synchronize_session=False)
    )
    db.commit()
    return record


def find_committed(
    db: Session, session_id: str, message_id: str | None
) -> Record | None:
    """The record already created by this exact message, if this is a network retry."""
    if not message_id:
        return None
    draft = db.scalar(
        select(Draft).where(
            Draft.session_id == session_id,
            Draft.confirm_message_id == message_id,
            Draft.state == DraftState.COMMITTED,
        )
    )
    if draft is None:
        return None
    return db.get(MODELS[draft.kind], draft.result_id)
