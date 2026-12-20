"""Builds the FastAPI app. Start it with: uvicorn app.main:app --reload"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api import admin, student
from app.api.body_limit import BodyLimitMiddleware
from app.api.errors import install_error_handlers
from app.config import FRONTEND_DIST, get_settings
from app.database.session import init_db

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
# httpx logs every provider URL at INFO. Not secret, but noise.
logging.getLogger("httpx").setLevel(logging.WARNING)
log = logging.getLogger("messmate")


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    settings = get_settings()
    if not settings.llm_configured:
        log.warning("GROQ_API_KEY is not set. Chat will return a setup error.")
    if settings.admin_token is None:
        log.warning("ADMIN_TOKEN is not set. The admin dashboard is disabled.")
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="MessMate", lifespan=lifespan)
    app.add_middleware(BodyLimitMiddleware, max_bytes=settings.max_request_bytes)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_methods=["GET", "POST", "PUT", "PATCH"],
        allow_headers=["Authorization", "Content-Type"],
    )
    install_error_handlers(app)
    app.include_router(student.router)
    app.include_router(admin.router)
    _serve_built_frontend(app)
    return app


def _serve_built_frontend(app: FastAPI) -> None:
    """If `npm run build` has been run, serve the site too, so one process and one
    URL are enough for a demo. In development, Vite serves the site instead."""
    index = FRONTEND_DIST / "index.html"
    if not index.exists():
        return
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"))

    @app.get("/", include_in_schema=False)
    @app.get("/admin", include_in_schema=False)
    @app.get("/kitchen", include_in_schema=False)
    def site():
        return FileResponse(index, headers={"Cache-Control": "no-cache"})

    @app.get("/favicon.svg", include_in_schema=False)
    def favicon():
        return FileResponse(FRONTEND_DIST / "favicon.svg")


app = create_app()
