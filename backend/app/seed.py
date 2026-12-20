"""Add demo data: python -m app.seed

Safe to run again. It fills in missing menus from yesterday to six days ahead and never
touches a menu that already exists. Everything it adds is marked as demo data.
"""

from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import local_today
from app.database.session import get_session_factory, init_db
from app.models.tables import DEMO_SESSION_PREFIX, Complaint, Menu
from app.services import complaint_service, praise_service, suggestion_service

FIRST_DAY, LAST_DAY = -1, 6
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
    for offset in range(FIRST_DAY, LAST_DAY + 1):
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
        select(func.count()).select_from(Complaint).where(Complaint.session_id.startswith(DEMO_SESSION_PREFIX))
    )
    if not already:
        yesterday = today - timedelta(days=1)
        dish = DEMO_MENUS[yesterday.toordinal() % len(DEMO_MENUS)]["dinner"][1]
        # Three invented people about one dish, so the grouping has something to group.
        for number, (category, description, meal_type, about) in enumerate(
            [
                ("hygiene", "Steel plates were still greasy when handed out", "lunch", None),
                ("food_quality", "It was far too salty", "dinner", dish),
                ("food_quality", "नमक बहुत ज़्यादा था", "dinner", dish),
                ("food_quality", "Could not finish it, too much salt", "dinner", dish),
            ]
        ):
            complaint = complaint_service.add_complaint(
                db,
                session_id=f"{DEMO_SESSION_PREFIX}-{number}",
                category=category,
                description=description,
                meal_type=meal_type,
                dish=about,
                incident_date=yesterday,
            )
            tickets.append(complaint.ticket_code)
        for number, words in enumerate(["Best one this month", "मज़ा आ गया, बहुत बढ़िया बना था"]):
            praise_service.add_praise(
                db,
                session_id=f"{DEMO_SESSION_PREFIX}-{number}",
                words=words,
                dish=DEMO_MENUS[yesterday.toordinal() % len(DEMO_MENUS)]["lunch"][0],
                meal_type="lunch",
                meal_date=yesterday,
            )
        for text in [
            "Serve fruit at breakfast twice a week",
            "Keep dinner open until 9:30 pm during exams",
            "Put the weekly menu up on Sunday evening",
        ]:
            suggestion_service.add_suggestion(db, session_id=DEMO_SESSION_PREFIX, suggestion=text)
    db.commit()
    return {"menus_added": menus_added, "tickets": tickets}


if __name__ == "__main__":
    init_db()
    with get_session_factory()() as session:
        result = seed(session)
    print(f"Demo menus added: {result['menus_added']}")
    print(f"Demo tickets added: {', '.join(result['tickets']) or 'none (already there)'}")
