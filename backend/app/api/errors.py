"""Every error leaves the API in one shape: {"error": {"code": ..., "message": ...}}."""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException

from app.services.errors import AppError

log = logging.getLogger("messmate.api")


def error_response(status: int, code: str, message: str, headers=None) -> JSONResponse:
    return JSONResponse(
        {"error": {"code": code, "message": message}}, status_code=status, headers=headers
    )


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    def app_error(_: Request, exc: AppError):
        return error_response(exc.status_code, exc.code, exc.message, exc.headers)

    @app.exception_handler(RequestValidationError)
    def validation_error(_: Request, exc: RequestValidationError):
        first = exc.errors()[0]
        field = ".".join(str(p) for p in first["loc"] if p not in ("body", "query", "path"))
        return error_response(422, "invalid_request", f"{field or 'request'}: {first['msg']}")

    @app.exception_handler(HTTPException)
    def http_error(_: Request, exc: HTTPException):
        return error_response(exc.status_code, "http_error", str(exc.detail), exc.headers)

    @app.exception_handler(SQLAlchemyError)
    def database_error(_: Request, exc: SQLAlchemyError):
        log.error("Database error", exc_info=exc)
        return error_response(
            500, "database_error", "The database had a problem. Nothing was saved. Try again."
        )

    @app.exception_handler(Exception)
    def unexpected_error(_: Request, exc: Exception):
        log.error("Unexpected error", exc_info=exc)
        return error_response(500, "server_error", "Something went wrong on the server.")
