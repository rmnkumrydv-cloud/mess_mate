"""What changes when MessMate is on a public address."""

import pytest
from fastapi.testclient import TestClient

from app.api import rate_limit
from app.config import get_settings
from app.database.session import make_engine
from app.main import create_app
from tests.conftest import ADMIN, SESSION


def test_one_address_cannot_use_up_the_model_quota(client, env, llm):
    env.setenv("CHAT_REQUESTS_PER_MINUTE", "2")
    get_settings.cache_clear()
    body = {"session_id": SESSION, "message": "hi"}
    for _ in range(2):
        llm.says("Hello!")
        assert client.post("/api/chat", json=body).status_code == 200
    response = client.post("/api/chat", json=body)
    assert response.status_code == 429
    assert response.json()["error"]["code"] == "too_many_requests"
    assert 1 <= int(response.headers["retry-after"]) <= 61
    assert client.get("/api/menu/today").status_code == 200  # only chat is limited


def test_limit_ends_after_a_minute(client, env, llm, monkeypatch):
    env.setenv("CHAT_REQUESTS_PER_MINUTE", "1")
    get_settings.cache_clear()
    clock = [1000.0]
    monkeypatch.setattr(rate_limit.time, "monotonic", lambda: clock[0])
    body = {"session_id": SESSION, "message": "hi"}
    llm.says("Hello!").says("Hello again!")
    assert client.post("/api/chat", json=body).status_code == 200
    assert client.post("/api/chat", json=body).status_code == 429
    clock[0] += 60
    assert client.post("/api/chat", json=body).status_code == 200


def test_guessing_tickets_is_slowed_but_real_ones_are_not(client, file_complaint):
    code = file_complaint()["ticket_code"]
    for _ in range(rate_limit.WRONG_TICKETS_PER_MINUTE):
        assert client.get("/api/complaints/MM-222222").status_code == 404
    assert client.get("/api/complaints/MM-222222").status_code == 429
    for _ in range(30):  # a student's page checks its own tickets all the time
        assert client.get(f"/api/complaints/{code}").status_code == 200


def test_refuses_to_start_where_sqlite_would_be_wiped(env):
    env.setenv("RENDER", "true")
    env.setenv("DATABASE_URL", "sqlite:///./messmate.db")
    get_settings.cache_clear()
    with pytest.raises(RuntimeError, match="DATABASE_URL"), TestClient(create_app()):
        pass


def test_demo_data_can_be_added_at_start(env):
    env.setenv("SEED_DEMO_DATA", "true")
    get_settings.cache_clear()
    for _ in range(2):  # a free host restarts often
        with TestClient(create_app()) as site:
            assert site.get("/api/menu/today").json()["available"] is True
            assert len(site.get("/api/admin/complaints", headers=ADMIN).json()) == 4


@pytest.mark.parametrize("scheme", ["postgres", "postgresql", "postgresql+psycopg"])
def test_addresses_from_hosted_databases_work(scheme):
    url = f"{scheme}://me:p%40ss@db.example.com/mess?sslmode=require&channel_binding=require"
    engine = make_engine(url)
    assert engine.url.drivername == "postgresql+psycopg"
    assert engine.url.password == "p@ss" and engine.url.query["sslmode"] == "require"
