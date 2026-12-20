"""From single complaints to shared issues.

Six people complaining about the same dal is one problem for the kitchen, not six. An
issue is not stored anywhere: it is complaints that share a date, meal, category, dish
and priority, grouped when somebody looks. (Priority, so that "insect in the dal" is
never buried inside "the dal is salty".) Each student keeps their own ticket and words.
"""

from collections import Counter
from dataclasses import dataclass
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import days_from_today
from app.models.enums import ComplaintCategory, ComplaintStatus, Priority
from app.models.tables import Complaint
from app.services import complaint_service

# Reports this close together are usually about the same thing. Two "staff behaviour"
# or "other" complaints usually are not, so those stay separate.
GROUPED_CATEGORIES = {
    ComplaintCategory.FOOD_QUALITY,
    ComplaintCategory.CONTAMINATION,
    ComplaintCategory.HYGIENE,
    ComplaintCategory.QUANTITY,
    ComplaintCategory.TIMING,
}
UNANSWERED = {ComplaintStatus.NEW, ComplaintStatus.ACKNOWLEDGED}
ALERT_PEOPLE = 3
RECENT_DAYS = 7


@dataclass
class Issue:
    complaints: list[Complaint]  # newest first, never empty

    @property
    def first(self) -> Complaint:
        return self.complaints[0]

    @property
    def people(self) -> int:
        """Different devices, the closest thing to people without asking for names."""
        return len({c.session_id for c in self.complaints})

    @property
    def unanswered(self) -> list[Complaint]:
        return [c for c in self.complaints if c.status in UNANSWERED]

    @property
    def is_open(self) -> bool:
        return any(c.status != ComplaintStatus.RESOLVED for c in self.complaints)

    @property
    def is_high(self) -> bool:
        return any(c.priority == Priority.HIGH for c in self.complaints)

    @property
    def is_demo(self) -> bool:
        return all(c.is_demo for c in self.complaints)

    @property
    def quotes(self) -> list[str]:
        return list(dict.fromkeys(c.description for c in self.complaints))[:3]

    @property
    def last_note(self) -> str | None:
        return next((c.admin_note for c in self.complaints if c.admin_note), None)


@dataclass
class Alert:
    """Several people reporting unsafe food at one meal may mean people are at risk."""

    incident_date: date
    meal_type: str
    people: int
    dishes: list[str]
    quotes: list[str]


def _group_key(c: Complaint) -> tuple:
    if c.category not in GROUPED_CATEGORIES:
        return ("single", c.id)
    return (c.incident_date, c.meal_type, c.category, c.dish, c.priority)


def recent_issues(db: Session) -> list[Issue]:
    """Issues from the last week. Open first, then unsafe, then most people."""
    groups: dict[tuple, list[Complaint]] = {}
    for complaint in _recent(db):
        groups.setdefault(_group_key(complaint), []).append(complaint)
    issues = [Issue(group) for group in groups.values()]
    return sorted(
        issues, key=lambda i: (i.is_open, i.is_high, i.people, i.first.id), reverse=True
    )


def safety_alerts(db: Session) -> list[Alert]:
    """A rule, not a judgement: high-priority reports about one meal, still unresolved,
    from at least ALERT_PEOPLE devices. Demo data never raises an alert."""
    meals: dict[tuple, list[Complaint]] = {}
    for c in _recent(db):
        if c.priority == Priority.HIGH and c.meal_type and not c.is_demo:
            if c.status != ComplaintStatus.RESOLVED:
                meals.setdefault((c.incident_date, c.meal_type), []).append(c)
    alerts = [
        Alert(
            incident_date=day,
            meal_type=meal,
            people=Issue(group).people,
            dishes=sorted({c.dish for c in group if c.dish}),
            quotes=Issue(group).quotes,
        )
        for (day, meal), group in meals.items()
    ]
    return sorted(
        (a for a in alerts if a.people >= ALERT_PEOPLE), key=lambda a: a.incident_date, reverse=True
    )


def others_reporting(db: Session, complaint: Complaint) -> int:
    """How many other real people have reported the same issue."""
    if complaint.category not in GROUPED_CATEGORIES:
        return 0
    same = db.scalars(
        select(Complaint).where(
            Complaint.incident_date == complaint.incident_date,
            Complaint.meal_type == complaint.meal_type,
            Complaint.category == complaint.category,
            Complaint.dish == complaint.dish,
            Complaint.priority == complaint.priority,
            Complaint.session_id != complaint.session_id,
        )
    )
    return len({c.session_id for c in same if not c.is_demo})


def dish_counts(db: Session, days: int = 30, limit: int = 5) -> list[tuple[str, int, int]]:
    """Dishes reported most: (dish, complaints, different days)."""
    rows = db.execute(
        select(Complaint.dish, Complaint.incident_date).where(
            Complaint.dish.is_not(None), Complaint.incident_date >= days_from_today(-days)
        )
    ).all()
    complaints = Counter(dish for dish, _ in rows)
    return [
        (dish, count, len({day for d, day in rows if d == dish}))
        for dish, count in complaints.most_common(limit)
    ]


def reply_to_complaints(
    db: Session, complaint_ids: list[int], note: str | None, status: str | None
) -> list[Complaint]:
    """One answer for everyone in an issue, all or nothing.

    It takes ids, not an issue, so the answer reaches exactly the people it was written
    for. Someone who reports a minute later is not told something about their complaint
    that the kitchen never said.
    """
    changed = [
        complaint_service.change_complaint(db, complaint_id, status, note)
        for complaint_id in dict.fromkeys(complaint_ids)
    ]
    db.commit()
    return changed


def _recent(db: Session) -> list[Complaint]:
    return list(
        db.scalars(
            select(Complaint)
            .where(Complaint.incident_date >= days_from_today(-RECENT_DAYS))
            .order_by(Complaint.id.desc())
        )
    )
