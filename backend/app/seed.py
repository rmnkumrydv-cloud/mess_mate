"""Add demo data: python -m app.seed

Safe to run again. It fills in missing menus for today and the next six days and never
touches a menu that already exists. Everything it adds is marked as demo data.
"""

from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import local_today
from app.database.session import get_session_factory, init_db
from app.models.tables import DEMO_SESSION_ID, Complaint, Menu
from app.services import complaint_service, suggestion_service

DAYS = 7
# Invented for the demo. Not any real hostel's menu.
DEMO_MENUS = [
    {
        "breakfast": ["Poha", "Boiled eggs", "Banana", "Chai"],
        "lunch": ["Rajma", "Jeera rice", "Roti", "Cucumber salad"],
        "dinner": ["Aloo gobi", "Dal tadka", "Roti", "Kheer"],
    },
    {
        "breakfast": ["Idli", "Sambar", "Coconut chutney", "Filter coffee"],
        "lunch": ["Chole", "Plain rice", "Roti", "Curd"],
        "dinner": ["Paneer butter masala", "Dal fry", "Roti", "Gulab jamun"],
    },
    {
        "breakfast": ["Aloo paratha", "Curd", "Pickle", "Chai"],
        "lunch": ["Kadhi pakora", "Steamed rice", "Roti", "Papad"],
        "dinner": ["Egg curry", "Mix veg", "Roti", "Rice"],
    },
]


def seed(db: Session) -> dict:
    today = local_today()
    menus_added = 0
    for offset in range(DAYS):
        day = today + timedelta(days=offset)
        for meal_type, items in DEMO_MENUS[day.toordinal() % len(DEMO_MENUS)].items():
            exists = db.scalar(
                select(Menu.id).where(Menu.menu_date == day, Menu.meal_type == meal_type)
            )
            if not exists:
                db.add(Menu(menu_date=day, meal_type=meal_type, items=items, is_demo=True))
                menus_added += 1

    tickets = []
    already = db.scalar(
        select(func.count()).select_from(Complaint).where(Complaint.session_id == DEMO_SESSION_ID)
    )
    if not already:
        for category, description, meal_type in [
            ("food_quality", "Dal at dinner was watery and had no salt", "dinner"),
            ("hygiene", "Steel plates were still greasy when handed out", "lunch"),
        ]:
            complaint = complaint_service.add_complaint(
                db,
                session_id=DEMO_SESSION_ID,
                category=category,
                description=description,
                meal_type=meal_type,
                incident_date=today - timedelta(days=1),
            )
            tickets.append(complaint.ticket_code)
        for text in [
            "Serve fruit at breakfast twice a week",
            "Keep dinner open until 9:30 pm during exams",
            "Put the weekly menu up on Sunday evening",
        ]:
            suggestion_service.add_suggestion(db, session_id=DEMO_SESSION_ID, suggestion=text)
    db.commit()
    return {"menus_added": menus_added, "tickets": tickets}


if __name__ == "__main__":
    init_db()
    with get_session_factory()() as session:
        result = seed(session)
    print(f"Demo menus added: {result['menus_added']}")
    print(f"Demo tickets added: {', '.join(result['tickets']) or 'none (already there)'}")
