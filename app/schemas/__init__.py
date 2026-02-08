"""Pydantic request/response schemas."""

from app.schemas.tts import ErrorDetail, TTSRequest, VoiceOut

__all__ = ["ErrorDetail", "TTSRequest", "VoiceOut"]
