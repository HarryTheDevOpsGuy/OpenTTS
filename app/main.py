"""
FastAPI application factory and lifespan.
Applies SSL patch at startup when NO_SSL_VERIFY or CA_BUNDLE is set.
"""

import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from app.config import get_settings
from app.routers import tts as tts_router
from app.ssl_patch import apply_ssl_patch

# Play page: app/static/play.html (single-file HTML + inline script).
_PLAY_HTML_PATH = Path(__file__).resolve().parent / "static" / "play.html"

_logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Startup: apply SSL patch when configured. Shutdown: nothing."""
    settings = get_settings()
    verify_ssl = not settings.no_ssl_verify
    ca_bundle = settings.ca_bundle
    if settings.no_ssl_verify and settings.ca_bundle:
        _logger.warning(
            "Both NO_SSL_VERIFY and CA_BUNDLE set; using custom CA bundle.",
        )
        verify_ssl = True
        ca_bundle = settings.ca_bundle
    if not verify_ssl or ca_bundle:
        apply_ssl_patch(verify_ssl, ca_bundle)
    yield


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(
        title="OpenTTS",
        description=(
            "Production-grade FastAPI backend for **Microsoft Edge TTS** (text-to-speech). "
            "Provides health check, list of available voices, and synthesis of text to MP3 audio. "
            "All TTS endpoints are under the **Text-to-Speech** tag. "
            "**To play audio in the browser:** use the [Play page](/play) (Swagger UI returns binary and cannot play it inline)."
        ),
        version="0.1.0",
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(tts_router.router, prefix="/api/v1")

    @app.get("/play", response_class=FileResponse, include_in_schema=False)
    def play_page() -> FileResponse:
        """Play page: country → language → gender → voice filters, finetune, generate & play."""
        return FileResponse(_PLAY_HTML_PATH, media_type="text/html")

    return app


app = create_app()
