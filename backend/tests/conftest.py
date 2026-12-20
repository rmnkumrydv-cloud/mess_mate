"""Each test gets its own temporary database file and a scripted stand-in for the LLM.

The real messmate.db and the real Groq API are never touched.
"""

import json
import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app import config
from app.agent.llm_client import LLMReply, ToolCall
from app.api import deps, rate_limit
from app.database import session as db_session

ADMIN = {"Authorization": "Bearer test-admin-token"}
SESSION = "test-session-1"


def empty_database(tmp_path) -> str:
    """SQLite by default. Set TEST_DATABASE_URL to run everything on PostgreSQL, using
    a database whose contents may be deleted."""
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        return f"sqlite:///{tmp_path / 'test.db'}"
    engine = db_session.make_engine(url)
    with engine.begin() as connection:
        connection.execute(text("DROP SCHEMA public CASCADE"))
        connection.execute(text("CREATE SCHEMA public"))
    engine.dispose()
    return url


def clear_caches():
    rate_limit.reset()
    config.get_settings.cache_clear()
    deps._groq_client.cache_clear()
    db_session.get_engine.cache_clear()
    db_session.get_session_factory.cache_clear()


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setitem(config.Settings.model_config, "env_file", None)  # ignore backend/.env
    monkeypatch.setenv("DATABASE_URL", empty_database(tmp_path))
    monkeypatch.setenv("ADMIN_TOKEN", "test-admin-token")
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    clear_caches()
    yield monkeypatch
    db_session.get_engine().dispose()
    clear_caches()


class ScriptedLLM:
    """Plays back prepared replies and records what it was sent."""

    def __init__(self):
        self.script = []
        self.calls = []

    def says(self, text):
        self.script.append(LLMReply(text, []))
        return self

    def calls_tool(self, name, _raw=None, **args):
        raw = _raw if _raw is not None else json.dumps(args, ensure_ascii=False)
        self.script.append(LLMReply("", [ToolCall(f"call_{len(self.script)}", name, raw)]))
        return self

    def fails(self, error):
        self.script.append(error)
        return self

    def complete(self, messages, tools, allow_tools):
        self.calls.append({"messages": list(messages), "allow_tools": allow_tools})
        assert self.script, "The agent called the LLM more often than this test expected"
        step = self.script.pop(0)
        if isinstance(step, Exception):
            raise step
        return step


@pytest.fixture
def llm():
    return ScriptedLLM()


@pytest.fixture
def client(env, llm):
    from app.main import create_app

    app = create_app()
    app.dependency_overrides[deps.get_llm_factory] = lambda: lambda: llm
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client


@pytest.fixture
def db(client):
    with db_session.get_session_factory()() as session:
        yield session


@pytest.fixture
def chat(client):
    """Send messages as a browser would, carrying the history along."""
    history = []

    def send(message, *, expect=200, **extra):
        body = {"session_id": SESSION, "message": message, "history": list(history), **extra}
        response = client.post("/api/chat", json=body)
        assert response.status_code == expect, response.text
        if expect == 200:
            history.append({"role": "user", "content": message})
            history.append({"role": "assistant", "content": response.json()["reply"]})
        return response.json()

    return send


@pytest.fixture
def file_complaint(chat, llm):
    """Take a complaint all the way through the conversation and return its data."""

    def run(category="food_quality", description="Dal was too salty", meal_type="lunch", **args):
        llm.calls_tool(
            "create_complaint",
            category=category,
            description=description,
            meal_type=meal_type,
            **args,
        )
        chat(f"{description} at {meal_type}")
        return chat("yes")["data"]

    return run
