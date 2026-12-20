"""Thanks for the kitchen. Same rules as complaints: a student's own words, a dish that
was really on the menu, and nothing saved without a yes."""

from collections import Counter
from dataclasses import dataclass
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import days_from_today, utc_now
from app.models.tables import Praise


@dataclass
class PraiseGroup:
    """Everyone who liked the same dish at the same meal."""

    praises: list[Praise]  # newest first, never empty

    @property
    def first(self) -> Praise:
        return self.praises[0]

    @property
    def people(self) -> int:
        return len({p.session_id for p in self.praises})


def add_praise(
    db: Session,
    *,
    session_id: str,
    words: str,
    dish: str | None,
    meal_type: str | None,
    meal_date: date,
) -> Praise:
    """Add praise to the open transaction. The caller commits."""
    row = Praise(
        session_id=session_id, words=words, dish=dish, meal_type=meal_type, meal_date=meal_date
    )
    db.add(row)
    db.flush()
    return row


def unheard(db: Session) -> list[PraiseGroup]:
    """Praise from the last week that has not been read out yet, most people first."""
    rows = db.scalars(
        select(Praise)
        .where(Praise.heard_at.is_(None), Praise.meal_date >= days_from_today(-7))
        .order_by(Praise.id.desc())
    )
    groups: dict[tuple, list[Praise]] = {}
    for row in rows:
        groups.setdefault((row.meal_date, row.meal_type, row.dish), []).append(row)
    return sorted((PraiseGroup(g) for g in groups.values()), key=lambda g: -g.people)


def mark_heard(db: Session, praise_ids: list[int]) -> int:
    rows = db.scalars(
        select(Praise).where(Praise.id.in_(praise_ids), Praise.heard_at.is_(None))
    ).all()
    for row in rows:
        row.heard_at = utc_now()
    db.commit()
    return len(rows)


def liked_dishes(db: Session, days: int = 30, limit: int = 5) -> list[tuple[str, int]]:
    """Dishes liked most: (dish, times)."""
    dishes = db.scalars(
        select(Praise.dish).where(
            Praise.dish.is_not(None), Praise.meal_date >= days_from_today(-days)
        )
    )
    return Counter(dishes).most_common(limit)
