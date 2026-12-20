"""Errors that are safe to show. Anything else becomes a generic 500."""


class AppError(Exception):
    status_code = 400
    code = "bad_request"

    def __init__(self, message: str, *, headers: dict[str, str] | None = None):
        super().__init__(message)
        self.message = message
        self.headers = headers


class NotFound(AppError):
    status_code = 404
    code = "not_found"


class InvalidTransition(AppError):
    status_code = 409
    code = "invalid_status_transition"


class Unauthorized(AppError):
    status_code = 401
    code = "admin_unauthorized"


class AdminNotConfigured(AppError):
    status_code = 503
    code = "admin_not_configured"


class TooManyRequests(AppError):
    status_code = 429
    code = "too_many_requests"


class LLMNotConfigured(AppError):
    status_code = 503
    code = "llm_not_configured"


class LLMTimeout(AppError):
    status_code = 504
    code = "llm_timeout"


class LLMRateLimited(AppError):
    status_code = 429
    code = "llm_rate_limited"


class LLMUnavailable(AppError):
    status_code = 502
    code = "llm_unavailable"
