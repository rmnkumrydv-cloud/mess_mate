"""Shabash: praise goes through the same gate, and the kitchen hears it first, once."""

import pytest
from sqlalchemy import text

from app.config import local_today
from app.database.session import get_engine, init_db
from app.models.tables import Complaint, Praise
from app.services import menu_service, praise_service
from tests.conftest import ADMIN


@pytest.fixture
def praise(db):
    def add(person, words="So good", dish="Kheer", meal_type="dinner"):
        row = praise_service.add_praise(
            db, session_id=person, words=words, dish=dish, meal_type=meal_type,
            meal_date=local_today(),
        )  # fmt: skip
        db.commit()
        return row

    return add


def briefing(client, language="en-IN"):
    return client.get("/api/admin/briefing", params={"language": language}, headers=ADMIN).json()


@pytest.mark.parametrize(
    "said,yes,language,ending",
    [
        ("The kheer at dinner was amazing", "yes", "en-IN", "Should I send it?"),
        ("डिनर की खीर कमाल की थी", "हाँ भेज दो", "hi-IN", "क्या भेज दूँ?"),
    ],
)
def test_praise_needs_a_yes(chat, llm, db, said, yes, language, ending):
    menu_service.save_menu(db, local_today(), "dinner", ["Kheer"])
    llm.calls_tool("send_praise", words=said, dish="kheer", meal_type="dinner")
    draft = chat(said, language=language)
    assert draft["action"]["type"] == "praise_draft" and draft["reply"].endswith(ending)
    assert said in draft["reply"] and db.query(Praise).count() == 0

    done = chat(yes, language=language)
    assert done["action"]["type"] == "praise_created" and done["data"]["dish"] == "Kheer"
    row = db.query(Praise).one()
    assert (row.words, row.dish, row.meal_type, row.heard_at) == (said, "Kheer", "dinner", None)
    assert db.query(Complaint).count() == 0


def test_declined_praise_is_not_saved(chat, llm, db):
    llm.calls_tool("send_praise", words="Nice food")
    chat("nice food")
    assert chat("no")["action"]["type"] == "praise_cancelled"
    assert db.query(Praise).count() == 0


def test_retry_does_not_thank_twice(chat, llm, db):
    llm.calls_tool("send_praise", words="Nice food")
    chat("nice food")
    for _ in range(2):
        assert chat("yes", message_id="message-0001")["action"]["type"] == "praise_created"
    assert db.query(Praise).count() == 1


def test_invented_dish_and_guessed_meal_are_dropped(chat, llm, db):
    llm.calls_tool("send_praise", words="Loved it", dish="Pizza", meal_type="lunch")
    data = chat("loved it")["data"]
    assert (data["dish"], data["meal_type"]) == (None, None)


@pytest.mark.parametrize("lie", ["I've told the kitchen you liked it!", "आपकी तारीफ़ भेज दी गई है।"])
def test_false_thanks_are_never_shown(chat, llm, db, lie):
    llm.says(lie)
    assert chat("tell them it was good")["reply"] != lie
    assert db.query(Praise).count() == 0


def test_kitchen_hears_good_news_once(client, praise):
    ids = [praise(p).id for p in ("person-a", "person-b")]
    praise("person-c", words="रोटी नरम थी", dish="Roti")
    body = briefing(client)["praise"]
    assert body["people"] == 3 and body["dishes"] == ["Kheer", "Roti"]
    assert body["spoken"].startswith(
        "First, the good news. 2 people liked the Kheer. In their words: “So good”."
    )
    assert briefing(client, "hi-IN")["praise"]["spoken"].startswith(
        "पहले अच्छी खबर। 2 लोगों को Kheer पसंद आया।"
    )
    url = "/api/admin/praise/heard"
    assert client.post(url, json={"ids": body["ids"]}, headers=ADMIN).json() == {"updated": 3}
    assert client.post(url, json={"ids": ids}, headers=ADMIN).json() == {"updated": 0}
    assert briefing(client)["praise"] is None


def test_praise_without_a_dish_or_meal(client, praise):
    praise("person-a", dish=None, meal_type=None)
    assert "One person liked the food today" in briefing(client)["praise"]["spoken"]


def test_liked_dishes(client, praise):
    praise("person-a")
    praise("person-b")
    praise("person-b", dish=None)
    body = client.get("/api/admin/issues", headers=ADMIN).json()
    assert body["liked_dishes"] == [{"dish": "Kheer", "times": 2}]


def test_marking_heard_needs_the_token(client):
    assert client.post("/api/admin/praise/heard", json={"ids": [1]}).status_code == 401


def test_drafts_table_from_version_two_is_replaced(client, chat, llm, db):
    """Its CHECK rule did not allow praise."""
    db.close()
    with get_engine().begin() as connection:
        connection.execute(text("DROP TABLE drafts"))
        connection.execute(
            text(
                "CREATE TABLE drafts (id INTEGER PRIMARY KEY, session_id VARCHAR(64), "
                "kind VARCHAR(20), payload JSON, state VARCHAR(20), confirm_message_id VARCHAR(64), "
                "result_id INTEGER, created_at TIMESTAMP, "
                "CONSTRAINT valid_kind CHECK (kind IN ('complaint', 'suggestion')))"
            )
        )
    init_db()
    llm.calls_tool("send_praise", words="Nice food")
    assert chat("nice food")["action"]["type"] == "praise_draft"
