from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.enums import MealType
from app.models.tables import Menu

MEAL_ORDER = [m.value for m in MealType]


def get_menus(db: Session, menu_date: date, meal_type: str | None = None) -> list[Menu]:
    """Saved menus for a date, breakfast first. Empty list if nothing is published."""
    query = select(Menu).where(Menu.menu_date == menu_date)
    if meal_type:
        query = query.where(Menu.meal_type == meal_type)
    # A menu saved with no items counts as not published.
    menus = [m for m in db.scalars(query) if m.items]
    return sorted(menus, key=lambda m: MEAL_ORDER.index(m.meal_type))


def find_dish(db: Session, name: str, menu_date: date, meal_type: str | None) -> str | None:
    """The saved menu item with this name, or None. Keeps `dish` a closed set."""
    for menu in get_menus(db, menu_date, meal_type):
        for item in menu.items:
            if item.casefold() == name.strip().casefold():
                return item
    return None


def save_menu(db: Session, menu_date: date, meal_type: str, items: list[str]) -> Menu:
    menu = db.scalar(
        select(Menu).where(Menu.menu_date == menu_date, Menu.meal_type == meal_type)
    )
    if menu is None:
        menu = Menu(menu_date=menu_date, meal_type=meal_type)
        db.add(menu)
    menu.items = items
    menu.is_demo = False  # a person has now vouched for this menu
    db.commit()
    db.refresh(menu)
    return menu
