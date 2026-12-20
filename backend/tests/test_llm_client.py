"""The real Groq SDK against a fake network: every failure maps to our own error."""

import json

import httpx
import pytest

from app.agent.llm_client import GroqClient, MalformedToolCall
from app.agent.tool_schemas import TOOL_DEFINITIONS
from app.config import Settings
from app.services.errors import LLMNotConfigured, LLMRateLimited, LLMTimeout, LLMUnavailable

SECRET = "gsk_secret_value"


def make_client(handler, **overrides):
    settings = Settings(_env_file=None, groq_api_key=SECRET, **overrides)
    return GroqClient(settings, httpx.Client(transport=httpx.MockTransport(handler)))


def ask(client):
    return client.complete([{"role": "user", "content": "hi"}], TOOL_DEFINITIONS, True)


def completion(message):
    return httpx.Response(
        200,
        json={
            "id": "x", "object": "chat.completion", "created": 1, "model": "m",
            "choices": [{"index": 0, "finish_reason": "stop", "message": message}],
        },
    )  # fmt: skip


def test_request_and_response_shapes():
    sent = {}

    def handler(request):
        sent.update(json.loads(request.content))
        function = {"name": "get_today_menu", "arguments": '{"meal_type":"lunch"}'}
        call = {"id": "c1", "type": "function", "function": function}
        return completion({"role": "assistant", "content": None, "tool_calls": [call]})

    reply = ask(make_client(handler))
    assert reply.tool_calls[0].name == "get_today_menu" and reply.content == ""
    assert sent["model"] == "openai/gpt-oss-120b" and sent["include_reasoning"] is False
    assert len(sent["tools"]) == 4 and sent["tool_choice"] == "auto"


def test_reasoning_options_are_only_sent_to_reasoning_models():
    sent = {}

    def handler(request):
        sent.update(json.loads(request.content))
        return completion({"role": "assistant", "content": "hi"})

    assert ask(make_client(handler, groq_model="some/other-model")).content == "hi"
    assert "reasoning_effort" not in sent


@pytest.mark.parametrize(
    "status,code,expected",
    [
        (400, "tool_use_failed", MalformedToolCall),
        (400, "something_else", LLMUnavailable),
        (401, "invalid_api_key", LLMNotConfigured),
        (404, "model_not_found", LLMNotConfigured),
        (429, "rate_limit_exceeded", LLMRateLimited),
        (503, "over_capacity", LLMUnavailable),
    ],
)
def test_http_failures(status, code, expected, caplog):
    def handler(request):
        error = {"message": f"provider detail {SECRET}", "code": code}
        return httpx.Response(status, json={"error": error}, headers={"retry-after": "9"})

    with pytest.raises(expected) as caught:
        ask(make_client(handler))
    assert SECRET not in caplog.text
    assert "provider detail" not in str(caught.value)


def test_timeout_and_connection_failure():
    def slow(request):
        raise httpx.ReadTimeout("slow")

    def offline(request):
        raise httpx.ConnectError("offline")

    with pytest.raises(LLMTimeout):
        ask(make_client(slow))
    with pytest.raises(LLMUnavailable):
        ask(make_client(offline))


def test_missing_key_is_a_clear_setup_error(client, env):
    """Through the real HTTP endpoint, with the real client factory."""
    from app.config import get_settings

    client.app.dependency_overrides.clear()
    env.delenv("GROQ_API_KEY")
    get_settings.cache_clear()
    response = client.post("/api/chat", json={"session_id": "test-session-1", "message": "hi"})
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "llm_not_configured"
    assert client.get("/api/health").json()["llm_configured"] is False
    assert client.get("/api/menu/today").status_code == 200  # the rest still works
