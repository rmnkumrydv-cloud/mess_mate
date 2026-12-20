"""One conversation turn, from the student's message to the reply.

    message -> is it a clear yes/no to a pending draft?
                 yes -> commit the draft   (no LLM)
                 no  -> cancel the draft   (no LLM)
               otherwise -> LLM loop: model -> tool -> model -> ... -> reply
"""

import json
import logging
from datetime import timedelta
from pathlib import Path
from typing import Protocol

from sqlalchemy.orm import Session

from app.agent import guards, replies
from app.agent.llm_client import LLMReply, MalformedToolCall
from app.agent.tool_schemas import TOOL_DEFINITIONS
from app.agent.tools import ToolContext, ToolResult, public_view, run_tool
from app.config import get_settings, local_today
from app.models.tables import Complaint, Draft, Praise
from app.schemas.api import (
    ChatAction,
    ChatRequest,
    ChatResponse,
)
from app.services import complaint_service, draft_service, menu_service
from app.services.errors import AppError
from app.services.text_match import classify_confirmation, has_devanagari

log = logging.getLogger("messmate.agent")

SYSTEM_PROMPT = (Path(__file__).parent / "prompts" / "messmate_system.txt").read_text("utf-8")
MAX_ROUNDS = 3  # the last round may only talk, so every turn ends
MAX_TURN_CHARS = 600


class LLM(Protocol):
    def complete(self, messages: list[dict], tools: list[dict], allow_tools: bool) -> LLMReply: ...


class Agent:
    def __init__(self, db: Session, get_llm):
        self.db = db
        # A function, not a client: yes/no turns must work even if the LLM is down
        # or has no key, so the client is only created when a turn really needs it.
        self.get_llm = get_llm

    # --- entry point ---

    def handle(self, request: ChatRequest) -> ChatResponse:
        lang = reply_language(request.message, request.language)

        # The same "yes" arriving twice, because the first response got lost.
        done = draft_service.find_committed(self.db, request.session_id, request.message_id)
        if done is not None:
            return self._committed_response(done, lang)

        draft = draft_service.get_pending(self.db, request.session_id)
        if draft is not None and not request.history:
            # The student cleared the chat, so the question is no longer on screen.
            draft_service.cancel_draft(self.db, draft)
            draft = None
        if draft is not None:
            decision = classify_confirmation(request.message)
            if decision == "yes" and not self._was_just_asked(request):
                # A yes to something else. Ask again instead of submitting.
                return ChatResponse(reply=replies.draft_reminder(draft, lang))
            if decision == "yes":
                return self._commit(draft, request.message_id, lang)
            if decision == "no":
                draft_service.cancel_draft(self.db, draft)
                return ChatResponse(
                    reply=replies.cancelled(draft.kind, lang),
                    action=ChatAction(type=f"{draft.kind}_cancelled", success=True),
                )
        return self._run_llm(request, draft, lang)

    # --- confirmation, no LLM involved ---

    @staticmethod
    def _was_just_asked(request: ChatRequest) -> bool:
        """Was our confirmation question the last thing MessMate said? The page can add
        its own lines in between, such as today's menu or news about another ticket."""
        last = request.history[-1]
        return last.role == "assistant" and last.content.rstrip().endswith(replies.QUESTIONS)

    def _commit(self, draft: Draft, message_id: str | None, lang: str) -> ChatResponse:
        draft_session = draft.session_id
        record = draft_service.commit_draft(self.db, draft, message_id)
        if record is None:  # another request answered this draft a moment ago
            record = draft_service.find_committed(self.db, draft_session, message_id)
        if record is None:
            return ChatResponse(reply=replies.already_answered(lang))
        return self._committed_response(record, lang)

    def _committed_response(self, record, lang: str) -> ChatResponse:
        others = 0
        if isinstance(record, Complaint):
            view = public_view(self.db, record)
            others = view.others_reporting
            kind, data = "complaint", view.model_dump(mode="json")
        elif isinstance(record, Praise):
            kind, data = "praise", {"words": record.words, "dish": record.dish}
        else:
            kind, data = "suggestion", {"suggestion": record.suggestion, "status": record.status}
        return ChatResponse(
            reply=replies.committed(record, lang, others),
            action=ChatAction(type=f"{kind}_created", success=True),
            data=data,
        )

    # --- LLM loop ---

    def _run_llm(self, request: ChatRequest, draft: Draft | None, lang: str) -> ChatResponse:
        llm = self.get_llm()
        history = request.history[-get_settings().max_history_turns :]
        context = ToolContext(
            db=self.db,
            session_id=request.session_id,
            student_messages=[request.message]
            + [turn.content for turn in history if turn.role == "user"],
        )
        state = self._state_message(request.session_id, draft)
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "system", "content": state},
            *({"role": t.role, "content": t.content[:MAX_TURN_CHARS]} for t in history),
            {"role": "user", "content": request.message},
        ]

        shown: ToolResult | None = None  # the latest result worth showing on screen
        retried = False
        round_number = 1
        while round_number <= MAX_ROUNDS:
            try:
                reply = llm.complete(messages, TOOL_DEFINITIONS, allow_tools=round_number < MAX_ROUNDS)
                if not reply.tool_calls and guards.leaks_tool_call(reply.content):
                    raise MalformedToolCall
            except MalformedToolCall:
                log.warning("Model produced a malformed tool call (retried=%s)", retried)
                if retried:
                    break
                retried = True
                continue
            except AppError:
                # The lookup worked and only the wording failed. Show the real result.
                if shown is not None:
                    break
                raise

            if not reply.tool_calls:
                return self._final(reply.content, shown, draft, messages, lang)

            messages.append(_assistant_tool_message(reply))
            for call in reply.tool_calls:
                result = run_tool(context, call.name, call.arguments)
                log.info("tool=%s result=%s", call.name, result.action or result.for_llm.get("error"))
                if result.is_draft:
                    return self._ask_to_confirm(request.session_id, result, lang)
                if result.action:
                    shown = result
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": call.id,
                        "content": _to_json(result.for_llm),
                    }
                )
            round_number += 1

        return self._final("", shown, draft, messages, lang)

    def _ask_to_confirm(self, session_id: str, result: ToolResult, lang: str) -> ChatResponse:
        draft = draft_service.get_pending(self.db, session_id)
        return ChatResponse(
            reply=replies.confirm_draft(draft, lang, result.data.get("similar_ticket")),
            action=ChatAction(type=result.action, success=True),
            data=result.data,
        )

    def _final(
        self,
        text: str,
        shown: ToolResult | None,
        draft: Draft | None,
        messages: list[dict],
        lang: str,
    ) -> ChatResponse:
        """Check the model's words, then attach the structured result."""
        seen = " ".join(str(m.get("content") or "") for m in messages)
        if text and guards.mentions_unknown_ticket(text, seen):
            log.warning("Blocked a reply with an invented ticket ID")
            text = ""
        elif text and shown is None and guards.claims_submission(text) and (
            draft is not None or "Submitted from this device" not in seen
        ):
            log.warning("Blocked a reply that claimed a submission")
            text = replies.not_submitted(lang) if draft is None else replies.draft_reminder(draft, lang)
            return ChatResponse(reply=text)

        if not text:
            text = (
                replies.from_tool_result(shown.action, shown.data, lang)
                if shown
                else replies.not_understood(lang)
            )
        # While a draft waits, every reply ends with the question about it. A later
        # "yes" is therefore always an answer to that question and nothing else.
        if draft is not None:
            text = f"{text} {replies.draft_reminder(draft, lang)}"
        return ChatResponse(
            reply=text,
            action=ChatAction(type=shown.action, success=shown.success) if shown else None,
            data=shown.data if shown else None,
        )

    def _state_message(self, session_id: str, draft: Draft | None) -> str:
        """Facts the model needs for this turn. Kept out of the fixed prompt so that
        the long part stays identical between requests and the provider can cache it."""
        today = local_today()
        lines = [
            f"Today is {today:%A} {today}. Yesterday was {today - timedelta(days=1)}. "
            f"Tomorrow is {today + timedelta(days=1)}."
        ]
        dishes = [
            f"- {label} {menu.meal_type}: {', '.join(menu.items)}"
            for label, day in (("today", today), ("yesterday", today - timedelta(days=1)))
            for menu in menu_service.get_menus(self.db, day)
        ]
        if dishes:
            lines.append(
                "Dish list, only for the dish field of create_complaint. "
                "For menu questions call get_today_menu:"
            )
            lines += dishes
        recent = complaint_service.recent_for_session(self.db, session_id)
        if recent:
            lines.append("Submitted from this device, newest first:")
            lines += [
                f"- {c.ticket_code}: {c.category}, {c.meal_type or 'no meal'}, {c.incident_date}"
                for c in recent
            ]
        if draft is not None:
            lines.append(
                f"A {draft.kind} draft is waiting for the student's yes: {_to_json(draft.payload)}. "
                "It is NOT submitted. If the student is correcting it, call the tool again with "
                "the full corrected details. Do not ask them to confirm; the app adds that."
            )
        return "\n".join(lines)


def reply_language(message: str, selected: str) -> str:
    """Hindi script always gets Hindi. Otherwise follow the language switch, because
    Hindi typed in English letters cannot be told apart reliably."""
    return "hi" if has_devanagari(message) or selected == "hi-IN" else "en"


def _assistant_tool_message(reply: LLMReply) -> dict:
    return {
        "role": "assistant",
        "content": reply.content or None,
        "tool_calls": [
            {
                "id": call.id,
                "type": "function",
                "function": {"name": call.name, "arguments": call.arguments},
            }
            for call in reply.tool_calls
        ],
    }


def _to_json(value: dict) -> str:
    return json.dumps(value, ensure_ascii=False, default=str)
