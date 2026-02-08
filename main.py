#!/usr/bin/env python3
"""Entrypoint: run the FastAPI app with uvicorn."""

import uvicorn

from app.config import get_settings

if __name__ == "__main__":
    settings = get_settings()
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=settings.port,
        log_level=settings.log_level,
        reload=True,
    )
