"""The conversation: tools, the confirmation gate, and what happens when the model misbehaves."""

import re
import threading
from datetime import timedelta

import pytest

from app.agent.llm_client import LLMReply, MalformedToolCall, ToolCall
from app.config import days_from_today, local_today, utc_now
from app.database.session import get_session_factory
from app.models.tables import Complaint, Draft, Suggestion
from app.services import draft_service, menu_service
from app.services.errors import LLMRateLimited, LLMTimeout
from tests.conftest import ADMIN, SESSION

SALTY = {"category": "food_quality", "description": "Food was very salty", "meal_type": "lunch"}


def complaints(db):
    db.expire_all()
    return db.query(Complaint).all()


# --- Menu ---


def test_menu_question_uses_the_database(chat, llm, db):
    menu_service.save_menu(db, local_today(), "dinner", ["Paneer", "Roti"])
    llm.calls_tool("get_today_menu", meal_type="dinner").says("Dinner is paneer and roti.")
    body = chat("What's for dinner?")
    assert body["reply"] == "Dinner is paneer and roti."
    assert body["action"] == {"type": "menu_found", "success": True}
    assert body["data"]["meals"][0]["items"] == ["Paneer", "Roti"]
    # The model was shown the real rows.
    assert "Paneer" in llm.calls[1]["messages"][-1]["content"]


def test_missing_menu_is_reported_as_missing(chat, llm):
    llm.calls_tool("get_today_menu").says("The menu has not been updated yet.")
    body = chat("menu?")
    assert body["action"] == {"type": "menu_unavailable", "success": False}
    assert body["data"]["meals"] == []


# --- The confirmation gate ---


def test_full_complaint_conversation(chat, llm, db):
    llm.says("Was this at breakfast, lunch or dinner?")
    assert chat("The food was very salty today")["action"] is None

    llm.calls_tool("create_complaint", **SALTY)
    draft = chat("Lunch")
    assert draft["action"]["type"] == "complaint_draft"
    assert "Food was very salty" in draft["reply"] and "Should I submit it?" in draft["reply"]
    assert complaints(db) == []  # nothing saved yet

    done = chat("Yes")  # no LLM step is scripted, so this must not need one
    assert done["action"] == {"type": "complaint_created", "success": True}
    row = complaints(db)[0]
    assert done["data"]["ticket_code"] == row.ticket_code
    assert re.fullmatch(r"MM-[2345679AFHKRXY]{6}", row.ticket_code)
    assert (row.status, row.priority, row.meal_type) == ("new", "normal", "lunch")
    assert row.incident_date == local_today()


def test_tool_call_alone_never_creates_a_complaint(chat, llm, db):
    """A model that calls create_complaint over and over still writes nothing."""
    for _ in range(3):
        llm.calls_tool("create_complaint", **SALTY)
        chat("the lunch was salty, I'm not sure what to do")
    assert complaints(db) == []


@pytest.mark.parametrize("word", ["no", "Cancel", "नहीं", "nahi rehne do", "don't submit it"])
def test_cancelled_complaint_is_not_saved(chat, llm, db, word):
    llm.calls_tool("create_complaint", **SALTY)
    chat("lunch was salty")
    assert chat(word)["action"]["type"] == "complaint_cancelled"
    assert complaints(db) == []
    llm.says("What would you like to report?")  # a later yes has nothing to confirm
    assert chat("yes")["action"] is None
    assert complaints(db) == []


@pytest.mark.parametrize("word", ["yes", "हाँ", "haan kar do", "जी, जमा कर दीजिए", "Yes, submit it"])
def test_yes_in_either_language(chat, llm, db, word):
    llm.calls_tool("create_complaint", **SALTY)
    chat("lunch was salty")
    assert chat(word)["action"]["type"] == "complaint_created"
    assert len(complaints(db)) == 1


def test_yes_but_is_a_correction_not_a_confirmation(chat, llm, db):
    llm.calls_tool("create_complaint", **SALTY)
    chat("lunch was salty")
    llm.calls_tool("create_complaint", **{**SALTY, "meal_type": "dinner"})
    body = chat("yes but it was dinner")
    assert body["action"]["type"] == "complaint_draft" and body["data"]["meal_type"] == "dinner"
    assert complaints(db) == []
    chat("yes")
    assert [c.meal_type for c in complaints(db)] == ["dinner"]


def test_changing_the_subject_keeps_the_question_visible(chat, llm, db):
    llm.calls_tool("create_complaint", **SALTY)
    chat("lunch was salty")
    llm.says("I only handle mess matters.")
    assert chat("who won the match?")["reply"].endswith("Should I submit it?")
    assert complaints(db) == []


def test_old_draft_expires(chat, llm, db):
    llm.calls_tool("create_complaint", **SALTY)
    chat("lunch was salty")
    db.query(Draft).update({"created_at": utc_now() - timedelta(minutes=16)})
    db.commit()
    llm.says("How can I help?")
    assert chat("yes")["action"] is None
    assert complaints(db) == []


def test_one_session_cannot_confirm_anothers_draft(chat, llm, db):
    llm.calls_tool("create_complaint", **SALTY)
    chat("lunch was salty")
    llm.says("Hello!")
    chat("yes", session_id="another-session")
    assert complaints(db) == []


# --- Repeated submissions ---


def test_network_retry_returns_the_same_ticket(chat, llm, db):
    llm.calls_tool("create_complaint", **SALTY)
    chat("lunch was salty")
    first = chat("yes", message_id="message-0001")
    again = chat("yes", message_id="message-0001")
    assert again["data"]["ticket_code"] == first["data"]["ticket_code"]
    assert len(complaints(db)) == 1


def test_two_simultaneous_confirmations_create_one_row(chat, llm, db):
    llm.calls_tool("create_complaint", **SALTY)
    chat("lunch was salty")
    barrier, results = threading.Barrier(2), []

    def confirm():
        with get_session_factory()() as own_session:
            draft = draft_service.get_pending(own_session, SESSION)
            barrier.wait()  # both have read the draft as pending
            results.append(draft_service.commit_draft(own_session, draft, None))

    threads = [threading.Thread(target=confirm) for _ in range(2)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert sorted(r is None for r in results) == [False, True]
    assert len(complaints(db)) == 1


def test_student_is_told_about_a_similar_open_ticket(chat, llm, file_complaint):
    first = file_complaint()["ticket_code"]
    llm.calls_tool("create_complaint", **{**SALTY, "description": "Salty again"})
    body = chat("lunch was salty again")
    assert body["data"]["similar_ticket"] == first and first in body["reply"]


# --- Validation ---


def test_model_cannot_guess_the_meal(chat, llm, db):
    llm.calls_tool("create_complaint", **SALTY).says("Which meal was it?")
    body = chat("The food was very salty")
    assert body["reply"] == "Which meal was it?"
    assert "missing_meal" in llm.calls[1]["messages"][-1]["content"]
    assert db.query(Draft).count() == 0


@pytest.mark.parametrize(
    "bad",
    [
        {"category": "terrible_food"},
        {"description": ""},
        {"description": "?!"},
        {"description": "x" * 501},
        {"meal_type": "brunch"},
        {"incident_date": str(days_from_today(1))},
        {"incident_date": str(days_from_today(-31))},
        {"incident_date": "yesterday"},
    ],
)
def test_invalid_complaint_arguments_are_refused(chat, llm, db, bad):
    llm.calls_tool("create_complaint", **{**SALTY, **bad}).says("Could you tell me more?")
    body = chat("lunch was bad")
    assert body["action"] is None
    assert "invalid_arguments" in llm.calls[1]["messages"][-1]["content"]
    assert db.query(Draft).count() == 0


@pytest.mark.parametrize(
    "name,raw,error",
    [
        ("run_sql", "{}", "unknown_tool"),
        ("create_complaint", "{not json", "invalid_json"),
        ("create_complaint", "[1, 2]", "invalid_arguments"),
        ("get_complaint_status", "{}", "invalid_arguments"),
    ],
)
def test_bad_tool_calls_do_not_crash(chat, llm, name, raw, error):
    llm.calls_tool(name, _raw=raw).says("Could you say that again?")
    assert chat("hello")["reply"] == "Could you say that again?"
    assert error in llm.calls[1]["messages"][-1]["content"]


@pytest.mark.parametrize(
    "body", [{"message": ""}, {"message": "   "}, {"message": "x" * 1001}, {"session_id": "a b"}]
)
def test_invalid_chat_requests(client, body):
    request = {"session_id": SESSION, "message": "hi", **body}
    response = client.post("/api/chat", json=request)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_request"


def test_history_sent_to_the_model_is_limited(client, llm):
    llm.says("Hi")
    history = [{"role": "user", "content": "y" * 3000}] * 40
    body = {"session_id": SESSION, "message": "hi", "history": history}
    assert client.post("/api/chat", json=body).status_code == 413  # over the size limit
    body["history"] = [{"role": "user", "content": "y" * 1000}] * 40
    assert client.post("/api/chat", json=body).status_code == 200
    sent = llm.calls[0]["messages"]
    assert len(sent) == 2 + 10 + 1 and len(sent[2]["content"]) == 600


# --- Priority ---


@pytest.mark.parametrize(
    "category,description,expected",
    [
        ("food_quality", "Rice was cold", "normal"),
        ("hygiene", "Tables not wiped", "high"),
        ("contamination", "Something in the sabzi", "high"),
        ("food_quality", "There was an insect in the dal", "high"),  # model chose badly
        ("other", "दाल में कीड़ा था", "high"),
        ("food_quality", "khane me baal mila", "high"),
        ("other", "The chair was broken", "normal"),  # "hair" inside "chair"
        ("other", "बाल्टी टूटी है", "normal"),  # "बाल" inside "बाल्टी"
    ],
)
def test_priority_is_decided_by_rules(file_complaint, category, description, expected):
    assert file_complaint(category=category, description=description)["priority"] == expected


def test_model_cannot_set_priority_or_status(file_complaint):
    data = file_complaint(priority="high", status="resolved", ticket_code="MM-FREE")
    assert (data["priority"], data["status"]) == ("normal", "new")
    assert data["ticket_code"] != "MM-FREE"


def test_high_priority_reply_does_not_claim_an_alert(chat, llm):
    llm.calls_tool("create_complaint", **{**SALTY, "category": "contamination"})
    chat("lunch had something in it")
    assert "can't alert anyone" in chat("yes")["reply"]


# --- Tracking and suggestions ---


def test_tracking_in_chat(chat, llm, client, file_complaint):
    code = file_complaint()["ticket_code"]
    client.patch("/api/admin/complaints/1", json={"status": "acknowledged"}, headers=ADMIN)
    llm.calls_tool("get_complaint_status", ticket_code=code).says(f"{code} is acknowledged.")
    body = chat("what happened to my complaint")
    assert body["data"]["status"] == "acknowledged"
    # The student did not need to say the code: this session's tickets are in the prompt.
    assert code in llm.calls[-2]["messages"][1]["content"]


def test_tracking_unknown_ticket(chat, llm):
    llm.calls_tool("get_complaint_status", ticket_code="MM-222222").says("I can't find that ticket.")
    assert chat("status of MM-222222")["action"] == {
        "type": "complaint_not_found",
        "success": False,
    }


def test_suggestion_needs_a_yes_too(chat, llm, db):
    llm.calls_tool("submit_suggestion", suggestion="नाश्ते में फल दें")
    body = chat("नाश्ते में फल दें")
    assert "नाश्ते में फल दें" in body["reply"] and db.query(Suggestion).count() == 0
    assert chat("हाँ")["action"]["type"] == "suggestion_created"
    assert db.query(Suggestion).one().suggestion == "नाश्ते में फल दें"


# --- When the model lies ---


@pytest.mark.parametrize(
    "lie",
    [
        "Your complaint has been submitted successfully.",
        "I have registered your complaint. Anything else?",
        "Done! Your ticket is MM-A82F19.",
        "आपकी शिकायत दर्ज कर दी गई है।",
        "Aapki shikayat darj kar di gayi hai.",
    ],
)
def test_false_success_is_never_shown(chat, llm, db, lie):
    llm.says(lie)
    body = chat("lunch was salty")
    assert body["reply"] != lie and body["action"] is None
    assert re.search(r"nothing (has been|was) submitted", body["reply"], re.I)
    assert complaints(db) == []


@pytest.mark.parametrize(
    "honest",
    [
        "Should I submit the complaint?",
        "It has not been submitted yet.",
        "Was this at lunch or dinner?",
        "क्या मैं शिकायत दर्ज कर दूँ?",
        "किस समय के खाने में यह समस्या थी?",
    ],
)
def test_honest_replies_pass_through(chat, llm, honest):
    llm.says(honest)
    assert chat("lunch was salty")["reply"] == honest


def test_model_may_confirm_a_real_submission(chat, llm, file_complaint):
    code = file_complaint()["ticket_code"]
    text = f"Yes, your complaint has been submitted. The ticket is {code}."
    llm.says(text)
    assert chat("did it go through?")["reply"] == text


def test_leaked_tool_syntax_is_retried(chat, llm):
    llm.says('<function=get_today_menu>{"meal_type": null}</function>').says("Hello!")
    assert chat("hi")["reply"] == "Hello!"


# --- When the provider fails ---


def test_llm_timeout(chat, llm):
    llm.fails(LLMTimeout("Too slow"))
    assert chat("hi", expect=504)["error"]["code"] == "llm_timeout"


def test_llm_rate_limit_keeps_retry_after(client, llm):
    llm.fails(LLMRateLimited("Busy", headers={"Retry-After": "7"}))
    response = client.post("/api/chat", json={"session_id": SESSION, "message": "hi"})
    assert response.status_code == 429 and response.headers["retry-after"] == "7"


def test_lookup_survives_a_failure_while_wording_it(chat, llm, db):
    menu_service.save_menu(db, local_today(), "lunch", ["Chole", "Rice"])
    llm.calls_tool("get_today_menu").fails(LLMRateLimited("Busy"))
    body = chat("menu")
    assert body["reply"] == "Lunch: Chole, Rice." and body["data"]["available"] is True


def test_malformed_tool_call_retried_once_then_honest(chat, llm):
    llm.fails(MalformedToolCall()).says("Hi!")
    assert chat("hi")["reply"] == "Hi!"
    llm.fails(MalformedToolCall()).fails(MalformedToolCall())
    assert "nothing was submitted" in chat("hi")["reply"]


def test_tool_rounds_are_limited(chat, llm):
    for _ in range(3):
        llm.calls_tool("get_complaint_status", ticket_code="MM-222222")
    assert "could not find" in chat("loop please")["reply"]
    assert [c["allow_tools"] for c in llm.calls] == [True, True, False]


def test_confirming_works_while_the_llm_is_down(chat, llm, db):
    llm.calls_tool("create_complaint", **SALTY)
    chat("lunch was salty")
    llm.fails(LLMTimeout("down"))  # must not be reached
    assert chat("yes")["action"]["type"] == "complaint_created"


def test_failed_save_leaves_the_draft_so_the_student_can_retry(chat, llm, db, monkeypatch):
    from sqlalchemy.exc import OperationalError

    from app.services import complaint_service

    llm.calls_tool("create_complaint", **SALTY)
    chat("lunch was salty")
    real = complaint_service.add_complaint

    def broken(*args, **kwargs):
        raise OperationalError("INSERT", {}, Exception("disk I/O error"))

    monkeypatch.setattr(complaint_service, "add_complaint", broken)
    assert chat("yes", expect=500)["error"]["code"] == "database_error"
    assert complaints(db) == []
    monkeypatch.setattr(complaint_service, "add_complaint", real)
    assert chat("yes")["action"]["type"] == "complaint_created"


def test_several_tool_calls_in_one_reply(chat, llm, db):
    menu_service.save_menu(db, local_today(), "lunch", ["Chole"])
    llm.script.append(
        LLMReply("", [ToolCall("a", "get_today_menu", "{}"), ToolCall("b", "nope", "{}")])
    )
    llm.says("Lunch is chole.")
    assert chat("menu")["data"]["available"] is True
