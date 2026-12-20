"""REST endpoints: menus, tickets, admin."""

import pytest
from sqlalchemy import inspect

from app.config import days_from_today, local_today
from app.database.session import get_engine
from app.models.tables import Complaint, Menu
from app.seed import seed
from tests.conftest import ADMIN


def put_menu(client, items, meal="lunch", day=None):
    body = {"menu_date": str(day or local_today()), "meal_type": meal, "items": items}
    return client.put("/api/admin/menu", json=body, headers=ADMIN)


# --- Menu ---


def test_menu_lookup_returns_saved_menu(client):
    put_menu(client, ["Rajma", "Rice"])
    body = client.get("/api/menu/today").json()
    assert body["available"] is True
    assert body["date"] == str(local_today())
    assert body["meals"][0]["items"] == ["Rajma", "Rice"]


def test_menu_lookup_for_unpublished_date(client):
    body = client.get("/api/menu", params={"date": "2020-01-01"}).json()
    assert body == {"date": "2020-01-01", "available": False, "meals": []}


def test_menu_rejects_bad_date(client):
    response = client.get("/api/menu", params={"date": "tomorrow"})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_request"


def test_admin_menu_update_replaces_and_student_sees_it(client, db):
    put_menu(client, ["Rajma"])
    response = put_menu(client, [" Chole ", "chole", "Puri"])
    assert response.json()["items"] == ["Chole", "Puri"]  # trimmed, repeats dropped
    assert client.get("/api/menu/today").json()["meals"][0]["items"] == ["Chole", "Puri"]
    assert db.query(Menu).count() == 1


def test_emptied_menu_counts_as_unavailable(client):
    put_menu(client, ["Rajma"])
    put_menu(client, [])
    assert client.get("/api/menu/today").json()["available"] is False


@pytest.mark.parametrize("change", [{"meal_type": "brunch"}, {"items": [""]}, {"items": ["x" * 81]}])
def test_admin_menu_rejects_bad_input(client, change):
    body = {"menu_date": str(local_today()), "meal_type": "lunch", "items": ["Dal"], **change}
    assert client.put("/api/admin/menu", json=body, headers=ADMIN).status_code == 422


# --- Tickets ---


def test_ticket_status(client, file_complaint):
    code = file_complaint()["ticket_code"]
    body = client.get(f"/api/complaints/{code}").json()
    assert (body["ticket_code"], body["status"]) == (code, "new")


def test_ticket_status_accepts_loosely_typed_codes(client, file_complaint):
    code = file_complaint()["ticket_code"]
    loose = " ".join(code.replace("-", "").lower())
    assert client.get(f"/api/complaints/{loose}").json()["ticket_code"] == code


def test_public_ticket_hides_private_fields(client, file_complaint):
    body = client.get(f"/api/complaints/{file_complaint()['ticket_code']}").json()
    assert not {"description", "session_id", "id"} & body.keys()


def test_unknown_ticket(client):
    response = client.get("/api/complaints/MM-999999")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


# --- Admin ---


ADMIN_ROUTES = [
    ("GET", "/api/admin/overview"),
    ("GET", "/api/admin/complaints"),
    ("PATCH", "/api/admin/complaints/1"),
    ("PUT", "/api/admin/menu"),
    ("GET", "/api/admin/suggestions"),
    ("PATCH", "/api/admin/suggestions/1"),
]


@pytest.mark.parametrize("method,path", ADMIN_ROUTES)
@pytest.mark.parametrize("header", [None, "Bearer wrong", "Basic test-admin-token", "Bearer "])
def test_admin_requires_the_right_token(client, method, path, header):
    headers = {"Authorization": header} if header else {}
    response = client.request(method, path, headers=headers, json={})
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "admin_unauthorized"


def test_admin_is_closed_when_no_token_is_configured(client, env):
    from app.config import get_settings

    env.delenv("ADMIN_TOKEN")
    get_settings.cache_clear()
    response = client.get("/api/admin/overview", headers={"Authorization": "Bearer "})
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "admin_not_configured"


def test_admin_status_update_and_note(client, file_complaint):
    code = file_complaint()["ticket_code"]
    row = client.get("/api/admin/complaints", headers=ADMIN).json()[0]
    assert row["description"] == "Dal was too salty"
    assert row["allowed_statuses"] == ["acknowledged", "in_progress"]

    response = client.patch(
        f"/api/admin/complaints/{row['id']}",
        json={"status": "in_progress", "admin_note": "Told the cook"},
        headers=ADMIN,
    )
    assert response.json()["status"] == "in_progress"
    public = client.get(f"/api/complaints/{code}").json()
    assert (public["status"], public["admin_note"]) == ("in_progress", "Told the cook")


@pytest.mark.parametrize("status", ["resolved", "closed"])
def test_admin_cannot_skip_or_invent_statuses(client, file_complaint, status):
    file_complaint()
    response = client.patch("/api/admin/complaints/1", json={"status": status}, headers=ADMIN)
    assert response.status_code in (409, 422)
    assert client.get("/api/admin/complaints", headers=ADMIN).json()[0]["status"] == "new"


def test_admin_unknown_complaint(client):
    response = client.patch("/api/admin/complaints/99", json={"status": "resolved"}, headers=ADMIN)
    assert response.status_code == 404


def test_overview_counts_real_rows(client, file_complaint):
    file_complaint()
    file_complaint(category="hygiene", description="Dirty plates", meal_type="dinner")
    body = client.get("/api/admin/overview", headers=ADMIN).json()
    assert (body["total_complaints"], body["new"], body["high_priority"]) == (2, 2, 1)


def test_suggestion_review(client, chat, llm):
    llm.calls_tool("submit_suggestion", suggestion="Serve fruit at breakfast")
    chat("please serve fruit at breakfast")
    chat("yes")
    row = client.get("/api/admin/suggestions", headers=ADMIN).json()[0]
    assert (row["suggestion"], row["status"]) == ("Serve fruit at breakfast", "new")
    url = f"/api/admin/suggestions/{row['id']}"
    assert client.patch(url, json={"status": "accepted"}, headers=ADMIN).status_code == 422
    assert client.patch(url, json={"status": "reviewed"}, headers=ADMIN).json()["status"] == "reviewed"


# --- Everything else ---


def test_health(client):
    body = client.get("/api/health").json()
    assert body["status"] == "ok" and body["llm_configured"] is True


def test_request_size_limit(client):
    response = client.post("/api/chat", content=b"x" * 70_000)
    assert response.status_code == 413
    chunks = (b"x" * 10_000 for _ in range(7))  # no content-length header
    assert client.post("/api/chat", content=chunks).status_code == 413


def test_database_failure_is_reported(client, db):
    Menu.__table__.drop(get_engine())
    response = client.get("/api/menu/today")
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "database_error"
    assert "menus" not in response.text  # no SQL in the message


def test_seed_is_labelled_and_safe_to_repeat(client, db):
    put_menu(client, ["Real food"])
    first = seed(db)
    second = seed(db)
    assert first["menus_added"] == 23 and len(first["tickets"]) == 4  # 8 days x 3, minus ours
    assert second == {"menus_added": 0, "tickets": []}
    meals = {m["meal_type"]: m for m in client.get("/api/menu/today").json()["meals"]}
    assert meals["lunch"]["items"] == ["Real food"] and meals["lunch"]["is_demo"] is False
    assert meals["dinner"]["is_demo"] is True
    assert all(c["is_demo"] for c in client.get("/api/admin/complaints", headers=ADMIN).json())


def test_data_survives_a_restart(client, file_complaint):
    from app.database.session import get_session_factory

    code = file_complaint()["ticket_code"]
    get_engine().dispose()
    get_engine.cache_clear()
    get_session_factory.cache_clear()
    with get_session_factory()() as fresh:
        assert fresh.query(Complaint).one().ticket_code == code
    assert set(inspect(get_engine()).get_table_names()) == {
        "menus", "complaints", "suggestions", "praises", "drafts",
    }  # fmt: skip
    assert days_from_today(0) == local_today()
