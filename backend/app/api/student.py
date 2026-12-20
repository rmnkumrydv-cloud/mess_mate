"""Public endpoints used by the student page."""

import logging
from datetime import date as Date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.agent.orchestrator import Agent
from app.api.deps import Db, get_llm_factory
from app.api.rate_limit import count_chat, count_wrong_ticket
from app.config import get_settings, local_today
from app.schemas.api import (
    ChatRequest,
    ChatResponse,
    ComplaintPublic,
    Health,
    MealMenu,
    MenuResponse,
)
from app.agent.tools import public_view
from app.services import complaint_service, menu_service
from app.services.errors import NotFound

log = logging.getLogger("messmate.api")
router = APIRouter(prefix="/api", tags=["student"])


@router.get("/health")
def health(db: Db) -> Health:
    try:
        db.execute(text("SELECT 1 FROM complaints LIMIT 1"))
        database = True
    except SQLAlchemyError:
        log.exception("Health check could not read the database")
        database = False
    settings = get_settings()
    return Health(
        status="ok" if database else "degraded",
        database=database,
        llm_configured=settings.llm_configured,
        admin_configured=settings.admin_token is not None,
        today=local_today(),
    )


def _menu_response(db, menu_date: Date) -> MenuResponse:
    menus = menu_service.get_menus(db, menu_date)
    return MenuResponse(
        date=menu_date,
        available=bool(menus),
        meals=[MealMenu.model_validate(m) for m in menus],
    )


@router.get("/menu/today")
def menu_today(db: Db) -> MenuResponse:
    return _menu_response(db, local_today())


@router.get("/menu")
def menu_for_date(db: Db, date: Annotated[Date, Query()]) -> MenuResponse:
    return _menu_response(db, date)


@router.post("/chat", dependencies=[Depends(count_chat)])
def chat(request: ChatRequest, db: Db, get_llm=Depends(get_llm_factory)) -> ChatResponse:
    return Agent(db, get_llm).handle(request)


@router.get("/complaints/{ticket_code}")
def complaint_status(ticket_code: str, db: Db, http: Request) -> ComplaintPublic:
    try:
        complaint = complaint_service.get_by_ticket(db, ticket_code[:60])
    except NotFound:
        count_wrong_ticket(http)  # slows down anyone trying codes one after another
        raise
    return public_view(db, complaint)
