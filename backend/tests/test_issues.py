"""Grouping complaints into issues, safety alerts, and the kitchen's side of the loop."""

import pytest
from sqlalchemy import text

from app.config import days_from_today, local_today
from app.database.session import get_engine, init_db
from app.models.tables import Complaint
from app.seed import seed
from app.services import complaint_service, menu_service
from app.services.text_match import classify_kitchen
from tests.conftest import ADMIN


@pytest.fixture
def report(db):
    """Add a complaint directly, as a given person."""

    def add(person, category="food_quality", description="Too salty", dish="Dal fry", **extra):
        fields = {"meal_type": "dinner", "incident_date": local_today(), **extra}
        row = complaint_service.add_complaint(
            db, session_id=person, category=category, description=description, dish=dish, **fields
        )
        db.commit()
        return row

    return add


def issues(client):
    return client.get("/api/admin/issues", headers=ADMIN).json()


def briefing(client, language="en-IN"):
    return client.get("/api/admin/briefing", params={"language": language}, headers=ADMIN).json()


def reply(client, ids, note="Less salt from tomorrow", status="in_progress"):
    body = {"complaint_ids": ids, "note": note, "status": status}
    return client.post("/api/admin/issues/reply", json=body, headers=ADMIN)


# --- The dish comes from the menu ---


@pytest.mark.parametrize(
    "said,stored", [("dal fry", "Dal fry"), ("Pizza", None), (None, None), ("", None)]
)
def test_dish_must_be_on_that_menu(file_complaint, db, said, stored):
    menu_service.save_menu(db, local_today(), "lunch", ["Dal fry", "Roti"])
    menu_service.save_menu(db, local_today(), "dinner", ["Pizza"])  # wrong meal for this one
    assert file_complaint(dish=said)["dish"] == stored


def test_model_is_shown_the_dish_names(chat, llm, db):
    menu_service.save_menu(db, local_today(), "lunch", ["Dal fry"])
    llm.says("Hello!")
    chat("hi")
    assert "today lunch: Dal fry" in llm.calls[0]["messages"][1]["content"]


def test_read_back_names_the_dish(chat, llm, db):
    menu_service.save_menu(db, local_today(), "lunch", ["Dal fry"])
    llm.calls_tool(
        "create_complaint", category="food_quality", description="Too salty",
        meal_type="lunch", dish="Dal fry",
    )  # fmt: skip
    assert "about Dal fry for lunch today" in chat("the dal at lunch was too salty")["reply"]


# --- Grouping ---


def test_same_dish_same_meal_is_one_issue(client, report):
    report("person-a")
    report("person-b", description="नमक ज़्यादा था")
    report("person-b", description="Salty again")  # the same person twice
    report("person-c", dish="Roti", description="Half cooked")
    report("person-d", incident_date=days_from_today(-1))
    found = [(i["dish"], i["people"], len(i["complaint_ids"])) for i in issues(client)["issues"]]
    assert sorted(found) == [("Dal fry", 1, 1), ("Dal fry", 2, 3), ("Roti", 1, 1)]


def test_unsafe_reports_are_not_buried_in_ordinary_ones(client, report):
    report("person-a", description="Too salty")
    report("person-b", description="There was an insect in it")  # same dish and category
    found = issues(client)["issues"]
    assert [(i["priority"], i["people"]) for i in found] == [("high", 1), ("normal", 1)]


def test_unrelated_categories_are_never_merged(client, report):
    report("person-a", category="other", dish=None)
    report("person-b", category="other", dish=None)
    assert [i["people"] for i in issues(client)["issues"]] == [1, 1]


def test_student_hears_how_many_others_reported_it(client, db, report, file_complaint):
    menu_service.save_menu(db, local_today(), "lunch", ["Dal fry"])
    report("person-a", meal_type="lunch")
    report("person-b", meal_type="lunch")
    report("demo-seed-1", meal_type="lunch")  # invented people do not count
    data = file_complaint(dish="Dal fry")
    assert data["others_reporting"] == 2
    assert client.get(f"/api/complaints/{data['ticket_code']}").json()["others_reporting"] == 2


def test_top_dishes(client, report):
    report("person-a")
    report("person-a", incident_date=days_from_today(-2))
    report("person-b", dish="Roti")
    report("person-b", incident_date=days_from_today(-31))  # too old to count
    assert issues(client)["top_dishes"][0] == {"dish": "Dal fry", "complaints": 2, "days": 2}


# --- Safety alerts ---


def test_alert_needs_three_different_people(client, report):
    for person in ("person-a", "person-b", "person-b"):
        report(person, category="contamination", description="Insect in it")
    assert issues(client)["alerts"] == []
    report("person-c", category="hygiene", dish=None, description="Dirty ladle")
    alert = issues(client)["alerts"][0]
    assert (alert["people"], alert["meal_type"], alert["dishes"]) == (3, "dinner", ["Dal fry"])


def test_ordinary_complaints_and_demo_data_never_alert(client, report):
    for n in range(5):
        report(f"person-{n}")  # salty, not unsafe
        report(f"demo-seed-{n}", category="contamination", description="Insect")
    assert issues(client)["alerts"] == []


def test_alert_ends_when_resolved(client, report):
    ids = [report(f"person-{n}", category="contamination").id for n in range(3)]
    assert len(issues(client)["alerts"]) == 1
    reply(client, ids)
    assert reply(client, ids, status="resolved").status_code == 200
    assert issues(client)["alerts"] == []


# --- The kitchen hears and answers ---


def test_briefing_reads_real_rows(client, report):
    report("person-a", description="Too salty")
    report("person-b", description="Too salty")
    body = briefing(client)
    assert "1 issue is waiting, from 2 people." in body["opening"]
    assert body["issues"][0]["spoken"] == (
        "Dinner today: 2 people complained about Dal fry. One said: “Too salty”."
    )
    hindi = briefing(client, "hi-IN")["issues"][0]["spoken"]
    assert hindi == "आज के डिनर में 2 लोगों ने Dal fry की शिकायत की। एक ने कहा: “Too salty”।"


def test_empty_briefing(client):
    body = briefing(client)
    assert body["issues"] == [] and "nothing waiting" in body["opening"]


def test_unsafe_food_is_read_first(client, report):
    for n in range(4):
        report(f"person-{n}")
    report("person-x", category="contamination", dish="Roti", description="Hair in it")
    assert briefing(client)["issues"][0]["dish"] == "Roti"


def test_long_briefing_is_cut_and_says_so(client, report):
    for n in range(7):
        report("person-a", dish=f"Dish {n}")
    body = briefing(client)
    assert (len(body["issues"]), body["not_read"]) == (5, 2)


def test_one_answer_reaches_everyone_who_reported(client, report):
    codes = [report(f"person-{n}").ticket_code for n in range(3)]
    ids = briefing(client)["issues"][0]["unanswered_ids"]
    assert reply(client, ids).json() == {"updated": 3, "people": 3}
    for code in codes:
        ticket = client.get(f"/api/complaints/{code}").json()
        assert (ticket["status"], ticket["admin_note"]) == ("in_progress", "Less salt from tomorrow")
    assert briefing(client)["issues"] == []


def test_late_reporter_does_not_get_an_answer_meant_for_others(client, report):
    report("person-a")
    ids = briefing(client)["issues"][0]["unanswered_ids"]
    late = report("person-b")  # arrives while the cook is speaking
    reply(client, ids)
    assert client.get(f"/api/complaints/{late.ticket_code}").json()["admin_note"] is None
    again = briefing(client)["issues"][0]
    assert again["unanswered_people"] == 1 and again["unanswered_ids"] == [late.id]


def test_group_answer_is_all_or_nothing(client, report, db):
    good = report("person-a")
    assert reply(client, [good.id, 999]).status_code == 404
    assert reply(client, [good.id], status="resolved").status_code == 409  # new -> resolved
    db.expire_all()
    row = db.get(Complaint, good.id)
    assert (row.status, row.admin_note) == ("new", None)


@pytest.mark.parametrize(
    "said,intent",
    [
        ("हाँ", "yes"), ("haan bhej do", "yes"), ("नहीं", "no"),
        ("अगला", "skip"), ("next", "skip"), ("aage", "skip"),
        ("फिर से सुनाओ", "repeat"), ("phir se", "repeat"),
        ("बस", "stop"), ("band karo", "stop"),
        ("अगली बार नमक कम डालेंगे", "other"),
        ("नहीं, कल से ठीक कर देंगे", "other"),
        ("we will use less salt next time", "other"),
        ("?!", "other"),
    ],
)  # fmt: skip
def test_kitchen_commands(client, said, intent):
    assert classify_kitchen(said) == intent
    body = client.post("/api/admin/kitchen/heard", json={"text": said}, headers=ADMIN).json()
    assert body == {"intent": intent}


@pytest.mark.parametrize(
    "method,path",
    [
        ("GET", "/api/admin/issues"),
        ("POST", "/api/admin/issues/reply"),
        ("GET", "/api/admin/briefing"),
        ("POST", "/api/admin/kitchen/heard"),
    ],
)
def test_kitchen_needs_the_token(client, method, path):
    assert client.request(method, path, json={}).status_code == 401


# --- A yes must answer our question ---


def test_yes_after_something_else_asks_again(client, chat, llm, db):
    llm.calls_tool("create_complaint", category="food_quality", description="Salty", meal_type="lunch")
    question = chat("lunch was salty")["reply"]
    history = [
        {"role": "user", "content": "lunch was salty"},
        {"role": "assistant", "content": question},
        {"role": "assistant", "content": "Lunch: Rajma, Rice"},  # added by the menu button
    ]
    body = {"session_id": "test-session-1", "message": "yes", "history": history}
    again = client.post("/api/chat", json=body).json()
    assert again["action"] is None and again["reply"].endswith("Should I submit it?")
    assert db.query(Complaint).count() == 0
    body["history"] = [*history, {"role": "assistant", "content": again["reply"]}]
    assert client.post("/api/chat", json=body).json()["action"]["type"] == "complaint_created"


def test_clearing_the_chat_drops_the_draft(client, chat, llm, db):
    llm.calls_tool("create_complaint", category="food_quality", description="Salty", meal_type="lunch")
    chat("lunch was salty")
    llm.says("Hello!")
    body = {"session_id": "test-session-1", "message": "yes", "history": []}
    assert client.post("/api/chat", json=body).json()["reply"] == "Hello!"
    assert db.query(Complaint).count() == 0


# --- Databases from the first version ---


def test_old_database_is_upgraded_in_place(client, db):
    seed(db)
    before = db.query(Complaint).count()
    db.close()
    with get_engine().begin() as connection:
        connection.execute(text("ALTER TABLE complaints DROP COLUMN dish"))
    init_db()
    init_db()  # and again, as on every start
    rows = client.get("/api/admin/complaints", headers=ADMIN).json()
    assert len(rows) == before and all(row["dish"] is None for row in rows)
