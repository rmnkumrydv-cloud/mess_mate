import secrets
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import utc_now
from app.models.enums import ComplaintStatus, Priority
from app.models.tables import Complaint
from app.services.errors import InvalidTransition, NotFound
from app.services.priority import assign_priority
from app.services.text_match import normalize_ticket_code

# Codes are read aloud and typed back, so this leaves out characters that look or
# sound alike (0/O, 1/I, 8/A, B/D/E/G/P/T, M/N, S/F).
TICKET_ALPHABET = "2345679AFHKRXY"
TICKET_LENGTH = 6

ALLOWED_TRANSITIONS: dict[str, list[str]] = {
    ComplaintStatus.NEW: [ComplaintStatus.ACKNOWLEDGED, ComplaintStatus.IN_PROGRESS],
    ComplaintStatus.ACKNOWLEDGED: [ComplaintStatus.IN_PROGRESS, ComplaintStatus.RESOLVED],
    ComplaintStatus.IN_PROGRESS: [ComplaintStatus.RESOLVED],
    ComplaintStatus.RESOLVED: [ComplaintStatus.IN_PROGRESS],  # reopen
}


def _new_ticket_code(db: Session) -> str:
    """14^6 = 7.5 million codes. The unique constraint is the real guarantee."""
    while True:
        body = "".join(secrets.choice(TICKET_ALPHABET) for _ in range(TICKET_LENGTH))
        code = f"MM-{body}"
        if db.scalar(select(Complaint.id).where(Complaint.ticket_code == code)) is None:
            return code


def add_complaint(
    db: Session,
    *,
    session_id: str,
    category: str,
    description: str,
    meal_type: str | None,
    incident_date: date,
    dish: str | None = None,
) -> Complaint:
    """Add a complaint to the open transaction. The caller commits."""
    complaint = Complaint(
        ticket_code=_new_ticket_code(db),
        session_id=session_id,
        category=category,
        description=description,
        meal_type=meal_type,
        dish=dish,
        incident_date=incident_date,
        priority=assign_priority(category, description),
        status=ComplaintStatus.NEW,
    )
    db.add(complaint)
    db.flush()
    return complaint


def get_by_ticket(db: Session, ticket_code: str) -> Complaint:
    code = normalize_ticket_code(ticket_code)
    complaint = db.scalar(select(Complaint).where(Complaint.ticket_code == code))
    if complaint is None:
        raise NotFound("No complaint has that ticket ID. Check the code and try again.")
    return complaint


def find_similar_open(
    db: Session,
    session_id: str,
    category: str,
    meal_type: str | None,
    incident_date: date,
    dish: str | None,
) -> Complaint | None:
    """An unresolved complaint this student already filed about the same thing."""
    return db.scalar(
        select(Complaint).where(
            Complaint.session_id == session_id,
            Complaint.category == category,
            Complaint.meal_type == meal_type,
            Complaint.dish == dish,
            Complaint.incident_date == incident_date,
            Complaint.status != ComplaintStatus.RESOLVED,
        )
    )


def recent_for_session(db: Session, session_id: str, limit: int = 3) -> list[Complaint]:
    return list(
        db.scalars(
            select(Complaint)
            .where(Complaint.session_id == session_id)
            .order_by(Complaint.id.desc())
            .limit(limit)
        )
    )


def list_complaints(db: Session, limit: int = 500) -> list[Complaint]:
    return list(db.scalars(select(Complaint).order_by(Complaint.id.desc()).limit(limit)))


def update_complaint(
    db: Session, complaint_id: int, status: str | None, admin_note: str | None
) -> Complaint:
    complaint = change_complaint(db, complaint_id, status, admin_note)
    db.commit()
    return complaint


def change_complaint(
    db: Session, complaint_id: int, status: str | None, admin_note: str | None
) -> Complaint:
    """Check and apply a change in the open transaction. The caller commits."""
    complaint = db.get(Complaint, complaint_id)
    if complaint is None:
        raise NotFound("That complaint does not exist.")
    if status and status != complaint.status:
        if status not in ALLOWED_TRANSITIONS[complaint.status]:
            raise InvalidTransition(
                f"A complaint cannot go from {complaint.status} to {status}."
            )
        complaint.status = status
    if admin_note is not None:
        complaint.admin_note = admin_note or None
    complaint.updated_at = utc_now()
    return complaint


def count_by_status(db: Session) -> dict[str, int]:
    rows = db.execute(select(Complaint.status, func.count()).group_by(Complaint.status))
    return {status: count for status, count in rows}


def count_high_priority(db: Session) -> int:
    return db.scalar(
        select(func.count()).select_from(Complaint).where(Complaint.priority == Priority.HIGH)
    )
