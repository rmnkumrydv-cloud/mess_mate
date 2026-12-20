"""Admin endpoints. Every route here needs the admin token."""

from fastapi import APIRouter, Depends

from app.api.deps import Db, require_admin
from app.schemas.api import (
    ComplaintAdmin,
    ComplaintUpdate,
    MealMenu,
    MenuUpdate,
    Overview,
    SuggestionAdmin,
    SuggestionUpdate,
)
from app.services import complaint_service, menu_service, suggestion_service

router = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=[Depends(require_admin)])


@router.get("/overview")
def overview(db: Db) -> Overview:
    counts = complaint_service.count_by_status(db)
    return Overview(
        total_complaints=sum(counts.values()),
        new=counts.get("new", 0),
        acknowledged=counts.get("acknowledged", 0),
        in_progress=counts.get("in_progress", 0),
        resolved=counts.get("resolved", 0),
        high_priority=complaint_service.count_high_priority(db),
        total_suggestions=suggestion_service.count_suggestions(db),
    )


@router.get("/complaints")
def list_complaints(db: Db) -> list[ComplaintAdmin]:
    return [ComplaintAdmin.from_row(c) for c in complaint_service.list_complaints(db)]


@router.patch("/complaints/{complaint_id}")
def update_complaint(complaint_id: int, body: ComplaintUpdate, db: Db) -> ComplaintAdmin:
    row = complaint_service.update_complaint(db, complaint_id, body.status, body.admin_note)
    return ComplaintAdmin.from_row(row)


@router.put("/menu")
def save_menu(body: MenuUpdate, db: Db) -> MealMenu:
    return MealMenu.model_validate(
        menu_service.save_menu(db, body.menu_date, body.meal_type, body.items)
    )


@router.get("/suggestions")
def list_suggestions(db: Db) -> list[SuggestionAdmin]:
    return [SuggestionAdmin.model_validate(s) for s in suggestion_service.list_suggestions(db)]


@router.patch("/suggestions/{suggestion_id}")
def review_suggestion(suggestion_id: int, body: SuggestionUpdate, db: Db) -> SuggestionAdmin:
    return SuggestionAdmin.model_validate(suggestion_service.mark_reviewed(db, suggestion_id))
