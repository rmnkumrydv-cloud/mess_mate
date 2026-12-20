"""Tool implementations and the registry of what the model may call.

Every tool takes validated arguments and returns a ToolResult built from database
rows. The model sees only `for_llm`. It never gets a session, a query or an id.
"""

import json
from collections.abc import Callable
from dataclasses import dataclass

from pydantic import BaseModel, ValidationError
from sqlalchemy.orm import Session

from app.agent.tool_schemas import (
    MEAL_REQUIRED,
    CreateComplaintArgs,
    GetComplaintStatusArgs,
    GetTodayMenuArgs,
    SendPraiseArgs,
    SubmitSuggestionArgs,
)
from app.config import local_today
from app.models.enums import DraftKind
from app.models.tables import Complaint
from app.schemas.api import ComplaintPublic, MealMenu
from app.services import complaint_service, draft_service, issue_service, menu_service
from app.services.errors import NotFound
from app.services.priority import assign_priority
from app.services.text_match import mentions_meal


def public_view(db: Session, complaint: Complaint) -> ComplaintPublic:
    """What a ticket holder may see, including how many others reported the same thing."""
    view = ComplaintPublic.model_validate(complaint)
    view.others_reporting = issue_service.others_reporting(db, complaint)
    return view


@dataclass
class ToolContext:
    db: Session
    session_id: str
    student_messages: list[str]  # this message and the student's recent ones


@dataclass
class ToolResult:
    for_llm: dict
    action: str | None = None
    success: bool = True
    data: dict | None = None
    is_draft: bool = False


def get_today_menu(ctx: ToolContext, args: GetTodayMenuArgs) -> ToolResult:
    menu_date = args.date or local_today()
    menus = menu_service.get_menus(ctx.db, menu_date, args.meal_type)
    data = {
        "date": menu_date.isoformat(),
        "requested_meal": args.meal_type,
        "available": bool(menus),
        "meals": [MealMenu.model_validate(m).model_dump(mode="json") for m in menus],
    }
    for_llm = {
        "date": data["date"],
        "meals": {m.meal_type: m.items for m in menus},
    }
    if not menus:
        for_llm["message"] = "The mess has not updated this menu. Say so. Do not guess."
    return ToolResult(
        for_llm, "menu_found" if menus else "menu_unavailable", bool(menus), data
    )


def create_complaint(ctx: ToolContext, args: CreateComplaintArgs) -> ToolResult:
    """Validate and save a draft. The complaint itself is written on confirmation."""
    if args.meal_type and not any(mentions_meal(m) for m in ctx.student_messages):
        args.meal_type = None  # the model guessed
    if args.meal_type is None and args.category in MEAL_REQUIRED:
        return ToolResult(
            {"error": "missing_meal", "message": "Ask which meal: breakfast, lunch or dinner."},
        )

    # The model may only choose a dish that was really on that menu.
    dish = args.dish and menu_service.find_dish(
        ctx.db, args.dish, args.incident_date, args.meal_type
    )
    similar = complaint_service.find_similar_open(
        ctx.db, ctx.session_id, args.category, args.meal_type, args.incident_date, dish
    )
    payload = {
        "category": args.category.value,
        "description": args.description,
        "meal_type": args.meal_type.value if args.meal_type else None,
        "dish": dish,
        "incident_date": args.incident_date.isoformat(),
    }
    draft_service.propose_draft(ctx.db, ctx.session_id, DraftKind.COMPLAINT, payload)
    data = {
        **payload,
        "priority": assign_priority(args.category, args.description).value,
        "similar_ticket": similar.ticket_code if similar else None,
    }
    return ToolResult({"status": "awaiting_confirmation"}, "complaint_draft", True, data, True)


def get_complaint_status(ctx: ToolContext, args: GetComplaintStatusArgs) -> ToolResult:
    try:
        row = complaint_service.get_by_ticket(ctx.db, args.ticket_code)
    except NotFound as exc:
        return ToolResult(
            {"error": "not_found", "message": exc.message},
            "complaint_not_found",
            False,
            {"ticket_code": args.ticket_code},
        )
    data = public_view(ctx.db, row).model_dump(mode="json")
    return ToolResult(data, "complaint_status", True, data)


def submit_suggestion(ctx: ToolContext, args: SubmitSuggestionArgs) -> ToolResult:
    """Save a draft. The suggestion itself is written on confirmation."""
    payload = {"suggestion": args.suggestion}
    draft_service.propose_draft(ctx.db, ctx.session_id, DraftKind.SUGGESTION, payload)
    return ToolResult(
        {"status": "awaiting_confirmation"}, "suggestion_draft", True, payload, True
    )


def send_praise(ctx: ToolContext, args: SendPraiseArgs) -> ToolResult:
    """Save a draft. The kitchen hears nothing until the student says yes."""
    if args.meal_type and not any(mentions_meal(m) for m in ctx.student_messages):
        args.meal_type = None  # the model guessed
    today = local_today()
    payload = {
        "words": args.words,
        "dish": args.dish and menu_service.find_dish(ctx.db, args.dish, today, args.meal_type),
        "meal_type": args.meal_type.value if args.meal_type else None,
        "meal_date": today.isoformat(),
    }
    draft_service.propose_draft(ctx.db, ctx.session_id, DraftKind.PRAISE, payload)
    return ToolResult({"status": "awaiting_confirmation"}, "praise_draft", True, payload, True)


# The complete list of things the model can cause to happen.
REGISTRY: dict[str, tuple[type[BaseModel], Callable[..., ToolResult]]] = {
    "get_today_menu": (GetTodayMenuArgs, get_today_menu),
    "create_complaint": (CreateComplaintArgs, create_complaint),
    "get_complaint_status": (GetComplaintStatusArgs, get_complaint_status),
    "submit_suggestion": (SubmitSuggestionArgs, submit_suggestion),
    "send_praise": (SendPraiseArgs, send_praise),
}


def run_tool(ctx: ToolContext, name: str, raw_arguments: str) -> ToolResult:
    """Look up, validate, execute. Bad calls come back to the model as an error result."""
    if name not in REGISTRY:
        return ToolResult({"error": "unknown_tool", "message": f"Use one of {list(REGISTRY)}."})
    args_model, function = REGISTRY[name]
    try:
        args = args_model.model_validate(json.loads(raw_arguments))
    except json.JSONDecodeError:
        return ToolResult({"error": "invalid_json", "message": "Arguments were not valid JSON."})
    except ValidationError as exc:
        problems = [
            f"{'.'.join(map(str, e['loc'])) or 'arguments'}: {e['msg']}" for e in exc.errors()
        ]
        return ToolResult({"error": "invalid_arguments", "message": "; ".join(problems)})
    return function(ctx, args)
