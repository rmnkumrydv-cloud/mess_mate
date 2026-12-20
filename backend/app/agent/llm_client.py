"""Thin wrapper around the Groq SDK.

Its job is to turn every way the provider can fail into one of our own errors, so
nothing above this file needs to know about Groq, and no provider error text can
reach a student.
"""

import logging
from dataclasses import dataclass

import groq

from app.config import Settings
from app.services.errors import LLMNotConfigured, LLMRateLimited, LLMTimeout, LLMUnavailable

log = logging.getLogger("messmate.llm")


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: str  # raw JSON text from the model, not yet trusted


@dataclass
class LLMReply:
    content: str
    tool_calls: list[ToolCall]


class MalformedToolCall(Exception):
    """The model produced a tool call the provider could not parse. Worth one retry."""


class GroqClient:
    def __init__(self, settings: Settings, http_client=None):
        if settings.groq_api_key is None:
            raise LLMNotConfigured(
                "The assistant is not set up yet: GROQ_API_KEY is missing on the server."
            )
        self._model = settings.groq_model
        self._client = groq.Groq(
            api_key=settings.groq_api_key.get_secret_value(),
            base_url=settings.groq_base_url,
            timeout=settings.llm_timeout_seconds,
            # The SDK's own retries can wait up to a minute on a 429. Someone holding
            # a phone should hear "try again" instead.
            max_retries=0,
            http_client=http_client,
        )

    def complete(self, messages: list[dict], tools: list[dict], allow_tools: bool) -> LLMReply:
        options = {}
        if self._model.startswith("openai/gpt-oss"):
            # These are reasoning models. Short replies need little reasoning, and the
            # reasoning text must never be shown.
            options = {"reasoning_effort": "low", "include_reasoning": False}
        try:
            response = self._client.chat.completions.create(
                model=self._model,
                messages=messages,
                tools=tools,
                tool_choice="auto" if allow_tools else "none",
                temperature=0.2,
                max_completion_tokens=700,
                **options,
            )
        except groq.APITimeoutError as exc:
            raise LLMTimeout("The assistant took too long to answer. Try again.") from exc
        except groq.RateLimitError as exc:
            retry_after = exc.response.headers.get("retry-after")
            raise LLMRateLimited(
                "The assistant is getting too many requests. Wait a minute and try again.",
                headers={"Retry-After": retry_after} if retry_after else None,
            ) from exc
        except groq.BadRequestError as exc:
            if _error_code(exc) == "tool_use_failed":
                raise MalformedToolCall from exc
            self._log_failure(exc)
            raise LLMUnavailable("The assistant could not process that.") from exc
        except (groq.AuthenticationError, groq.PermissionDeniedError, groq.NotFoundError) as exc:
            self._log_failure(exc)
            raise LLMNotConfigured(
                "The assistant is not set up correctly. "
                "Check GROQ_API_KEY and GROQ_MODEL on the server."
            ) from exc
        except groq.APIError as exc:
            self._log_failure(exc)
            raise LLMUnavailable("The assistant is unavailable right now. Try again.") from exc

        message = response.choices[0].message
        return LLMReply(
            content=(message.content or "").strip(),
            tool_calls=[
                ToolCall(call.id, call.function.name, call.function.arguments or "{}")
                for call in (message.tool_calls or [])
            ],
        )

    def _log_failure(self, exc: groq.APIError) -> None:
        # Type, status and error code only. Provider messages can echo the request.
        log.error(
            "Groq request failed: %s status=%s code=%s model=%s",
            type(exc).__name__,
            getattr(exc, "status_code", None),
            _error_code(exc),
            self._model,
        )


def _error_code(exc: groq.APIError) -> str | None:
    body = exc.body if isinstance(exc.body, dict) else {}
    error = body.get("error", body)
    return error.get("code") if isinstance(error, dict) else None
