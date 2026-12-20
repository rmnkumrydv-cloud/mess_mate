"""Admin endpoints. Every route here needs the admin token."""

from typing import Literal

from fastapi import APIRouter, Depends

from app.api.deps import Db, require_admin
from app.schemas.api import (
    AlertOut,
    Briefing,
    BriefingIssue,
    BriefingPraise,
    ComplaintAdmin,
    ComplaintUpdate,
    DishCount,
    HeardIntent,
    HeardText,
    IssueOut,
    IssueReply,
    IssuesResponse,
    LikedDish,
    MealMenu,
    MenuUpdate,
    Overview,
    PraiseHeard,
    SuggestionAdmin,
    SuggestionUpdate,
)
from app.services import (
    briefing,
    complaint_service,
    issue_service,
    menu_service,
    praise_service,
    suggestion_service,
)
from app.services.text_match import classify_kitchen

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


@router.get("/issues")
def list_issues(db: Db) -> IssuesResponse:
    return IssuesResponse(
        alerts=[AlertOut.model_validate(a) for a in issue_service.safety_alerts(db)],
        issues=[IssueOut.from_issue(i) for i in issue_service.recent_issues(db)],
        top_dishes=[
            DishCount(dish=dish, complaints=count, days=days)
            for dish, count, days in issue_service.dish_counts(db)
        ],
        liked_dishes=[
            LikedDish(dish=dish, times=times) for dish, times in praise_service.liked_dishes(db)
        ],
    )


@router.post("/issues/reply")
def reply_to_issue(body: IssueReply, db: Db) -> dict[str, int]:
    rows = issue_service.reply_to_complaints(db, body.complaint_ids, body.note, body.status)
    return {"updated": len(rows), "people": len({c.session_id for c in rows})}


@router.get("/briefing")
def kitchen_briefing(db: Db, language: Literal["hi-IN", "en-IN"] = "hi-IN") -> Briefing:
    """What the kitchen page reads out, in order."""
    lang = language[:2]
    waiting = [i for i in issue_service.recent_issues(db) if i.unanswered]
    alerts = issue_service.safety_alerts(db)
    read = waiting[: briefing.MAX_ISSUES]
    praise = praise_service.unheard(db)
    return Briefing(
        opening=briefing.opening(waiting, alerts, lang),
        praise=BriefingPraise(
            ids=[p.id for group in praise for p in group.praises],
            people=len({p.session_id for group in praise for p in group.praises}),
            dishes=list(dict.fromkeys(g.first.dish for g in praise if g.first.dish)),
            quotes=[g.first.words for g in praise[: briefing.MAX_PRAISE]],
            spoken=briefing.good_news(praise, lang),
        )
        if praise
        else None,
        issues=[BriefingIssue.from_issue(i, spoken=briefing.describe(i, lang)) for i in read],
        not_read=len(waiting) - len(read),
        alerts=[AlertOut.model_validate(a) for a in alerts],
    )


@router.post("/praise/heard")
def praise_heard(body: PraiseHeard, db: Db) -> dict[str, int]:
    """The kitchen has listened to these, so do not read them out again."""
    return {"updated": praise_service.mark_heard(db, body.ids)}


@router.post("/kitchen/heard")
def kitchen_heard(body: HeardText) -> HeardIntent:
    """Is this a command (yes, next, repeat, stop) or an answer for the students?"""
    return HeardIntent(intent=classify_kitchen(body.text))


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
