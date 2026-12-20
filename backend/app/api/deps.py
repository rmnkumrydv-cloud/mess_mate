"""Shared FastAPI dependencies."""

import secrets
from collections.abc import Callable
from functools import lru_cache
from typing import Annotated

from fastapi import Depends, Header
from sqlalchemy.orm import Session

from app.agent.llm_client import GroqClient
from app.config import get_settings
from app.database.session import get_db
from app.services.errors import AdminNotConfigured, Unauthorized

Db = Annotated[Session, Depends(get_db)]


@lru_cache
def _groq_client() -> GroqClient:
    return GroqClient(get_settings())  # one client, so connections are reused


def get_llm_factory() -> Callable:
    return _groq_client


def require_admin(authorization: Annotated[str | None, Header()] = None) -> None:
    expected = get_settings().admin_token
    if expected is None:
        raise AdminNotConfigured("Admin access is off: ADMIN_TOKEN is not set on the server.")
    scheme, _, token = (authorization or "").partition(" ")
    # compare_digest takes the same time however many characters match.
    if scheme.lower() != "bearer" or not secrets.compare_digest(
        token.encode(), expected.get_secret_value().encode()
    ):
        raise Unauthorized("That admin token is not correct.")
