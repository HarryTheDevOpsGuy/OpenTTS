"""
TTS API routes: health, list voices, synthesize speech.
"""

import logging
import secrets
from typing import Optional

from fastapi import APIRouter, Body, Depends, HTTPException, Query
from fastapi.openapi.models import Example
from fastapi.responses import PlainTextResponse, Response

from app.config import Settings, get_settings
from app.schemas.tts import ErrorDetail, TTSRequest
from app.services import tts_service

_logger = logging.getLogger(__name__)

router = APIRouter(
    tags=["Text-to-Speech"],
    responses={
        500: {"description": "Internal server or synthesis error", "model": ErrorDetail},
    },
)


def _settings() -> Settings:
    return get_settings()


def _tts_params_from_body(body: TTSRequest, settings: Settings) -> tuple[str, str, str, str, str]:
    """Extract and normalize voice, rate, volume, pitch, boundary from request body and settings."""
    voice = (body.voice or "").strip() or settings.default_voice
    rate = body.rate or "+0%"
    volume = body.volume or "+0%"
    pitch = body.pitch or "+0Hz"
    boundary = (body.boundary or "SentenceBoundary").strip() or "SentenceBoundary"
    if boundary not in ("WordBoundary", "SentenceBoundary"):
        boundary = "SentenceBoundary"
    return voice, rate, volume, pitch, boundary


def _build_multipart_audio_srt(audio_bytes: bytes, srt: str, boundary: str) -> bytes:
    """Build multipart/mixed body: first part audio/mpeg, second part text/plain SRT."""
    b_boundary = boundary.encode("ascii")
    srt_bytes = (srt or "").encode("utf-8")
    parts = [
        b"--" + b_boundary + b"\r\n",
        b"Content-Type: audio/mpeg\r\nContent-Disposition: attachment; filename=\"tts.mp3\"\r\n\r\n",
        audio_bytes,
        b"\r\n--" + b_boundary + b"\r\n",
        b"Content-Type: text/plain; charset=utf-8\r\nContent-Disposition: attachment; filename=\"tts.srt\"\r\n\r\n",
        srt_bytes,
        b"\r\n--" + b_boundary + b"--\r\n",
    ]
    return b"".join(parts)


@router.get(
    "/health",
    summary="Health check",
    description="Liveness probe. Returns 200 when the service is up and ready to accept requests.",
    responses={
        200: {
            "description": "Service is healthy",
            "content": {
                "application/json": {
                    "example": {"status": "ok"},
                    "schema": {"type": "object", "properties": {"status": {"type": "string", "example": "ok"}}},
                }
            },
        },
    },
)
async def health() -> dict[str, str]:
    """Liveness check."""
    return {"status": "ok"}


@router.get(
    "/voices",
    summary="List available voices",
    description=(
        "Returns Microsoft Edge TTS voices (same as `edge-tts --list-voices`). "
        "Optionally filter by **locale** and/or **gender** (Female, Male). "
        "Use **ShortName** in the `voice` field of POST /tts and POST /tts/subtitles."
    ),
    responses={
        200: {
            "description": "List of voice objects (ShortName, Gender, Locale, FriendlyName, etc.).",
            "content": {
                "application/json": {
                    "example": [
                        {"ShortName": "en-US-JennyNeural", "Gender": "Female", "Locale": "en-US"},
                        {"ShortName": "en-US-GuyNeural", "Gender": "Male", "Locale": "en-US"},
                    ]
                }
            },
        },
    },
)
async def list_voices(
    locale: Optional[str] = Query(
        default=None,
        description="Filter by locale (e.g. en-US, en-GB, hi-IN).",
        examples=["en-US", "en-GB"],
    ),
    gender: Optional[str] = Query(
        default=None,
        description="Filter by gender: Female or Male.",
        examples=["Female", "Male"],
    ),
) -> list[dict]:
    """List available voices, optionally filtered by locale and gender."""
    voices = await tts_service.list_voices(locale=locale, gender=gender)
    return voices


@router.post(
    "/tts",
    summary="Synthesize text to speech",
    description=(
        "Converts the given **text** to speech using Microsoft Edge TTS and returns the audio as MP3. "
        "**Required:** request body field **text** (non-empty string). "
        "**Optional:** **voice**, **rate**, **volume**, **pitch**, **boundary**, **include_subtitles**. "
        "When **include_subtitles** is true, response is multipart (first part: MP3, second part: SRT); one TTS stream used for both. "
        "Text length must not exceed MAX_TEXT_LENGTH. "
        "To play in the browser use the [Play page](/play)."
    ),
    response_class=Response,
    response_description="MP3 audio, or multipart (audio + SRT) when include_subtitles is true.",
    responses={
        200: {
            "description": "Audio only (audio/mpeg) or multipart/mixed (audio + SRT when include_subtitles=true).",
            "content": {
                "audio/mpeg": {"schema": {"type": "string", "format": "binary"}},
                "multipart/mixed": {"schema": {"type": "string", "format": "binary"}},
            },
        },
        422: {
            "description": "Validation error: empty text, text too long, or invalid parameter format.",
            "model": ErrorDetail,
        },
        500: {
            "description": "Speech synthesis failed (e.g. invalid voice, network or upstream error).",
            "model": ErrorDetail,
        },
    },
)
async def synthesize(
    body: TTSRequest = Body(
        ...,
        openapi_examples={
            "minimal": Example(
                summary="Text only (required)",
                description="Only the required **text** field. All optional params use server defaults.",
                value={"text": "Hello, world!"},
            ),
            "with_voice_and_rate": Example(
                summary="With optional voice and rate",
                description="Shows optional **voice** and **rate**.",
                value={
                    "text": "Welcome to the guide.",
                    "voice": "en-GB-SoniaNeural",
                    "rate": "-10%",
                },
            ),
            "all_optional": Example(
                summary="All optional parameters",
                description="Every body field including **include_subtitles**.",
                value={
                    "text": "Example with all optional parameters.",
                    "voice": "en-US-JennyNeural",
                    "rate": "+0%",
                    "volume": "+0%",
                    "pitch": "+0Hz",
                    "include_subtitles": False,
                },
            ),
            "with_subtitles": Example(
                summary="Audio + SRT in one request",
                description="Returns multipart: MP3 then SRT.",
                value={"text": "Hello, world!", "include_subtitles": True},
            ),
        },
    ),
    settings: Settings = Depends(_settings),
) -> Response:
    """
    Synthesize text to speech and return MP3 audio (or multipart audio+SRT when include_subtitles=true).

    **Required:** `text`. **Optional:** `voice`, `rate`, `volume`, `pitch`, `boundary`, `include_subtitles`.
    """
    if len(body.text) > settings.max_text_length:
        raise HTTPException(
            status_code=422,
            detail=f"Text length exceeds maximum allowed ({settings.max_text_length} characters).",
        )
    voice, rate, volume, pitch, boundary = _tts_params_from_body(body, settings)
    include_subtitles = body.include_subtitles is True

    try:
        if include_subtitles:
            audio_bytes, srt = await tts_service.generate_audio_and_srt(
                text=body.text,
                voice=voice,
                rate=rate,
                volume=volume,
                pitch=pitch,
                boundary=boundary,
            )
        else:
            audio_bytes = await tts_service.generate_audio_bytes(
                text=body.text,
                voice=voice,
                rate=rate,
                volume=volume,
                pitch=pitch,
                boundary=boundary,
            )
            srt = ""
    except Exception as e:
        _logger.exception("TTS generation failed")
        raise HTTPException(
            status_code=500,
            detail="Speech synthesis failed. Please try again later.",
        ) from e
    if not audio_bytes:
        _logger.warning("TTS returned no audio bytes")
        raise HTTPException(
            status_code=500,
            detail="Speech synthesis produced no audio. Please try again or use a different voice.",
        )

    if include_subtitles:
        multipart_boundary = "----opentts_" + secrets.token_hex(8)
        body_bytes = _build_multipart_audio_srt(audio_bytes, srt, multipart_boundary)
        return Response(
            content=body_bytes,
            media_type=f"multipart/mixed; boundary={multipart_boundary}",
        )
    return Response(
        content=audio_bytes,
        media_type="audio/mpeg",
        headers={
            "Content-Disposition": 'inline; filename="tts.mp3"',
        },
    )


@router.post(
    "/tts/subtitles",
    summary="Generate SRT subtitles",
    description=(
        "Generates SRT subtitles for the given text using the same Microsoft Edge TTS stream as POST /tts. "
        "Same request body: **text** (required), **voice**, **rate**, **volume**, **pitch**, **boundary**. "
        "**boundary**: `SentenceBoundary` (default, one cue per sentence) or `WordBoundary` (one cue per word). "
        "Matches `edge-tts --write-subtitles` behavior. Returns **text/plain** SRT."
    ),
    response_class=PlainTextResponse,
    response_description="SRT subtitle file (text/plain).",
    responses={
        200: {
            "description": "SRT subtitles (Content-Type: text/plain; charset=utf-8).",
            "content": {"text/plain": {"schema": {"type": "string"}}},
        },
        422: {"description": "Validation error.", "model": ErrorDetail},
        500: {"description": "Subtitle generation failed.", "model": ErrorDetail},
    },
)
async def generate_subtitles(
    body: TTSRequest = Body(
        ...,
        openapi_examples={
            "minimal": Example(summary="Text only", value={"text": "Hello, world!"}),
            "with_boundary": Example(
                summary="Word-level subtitles",
                value={"text": "Hello, world!", "boundary": "WordBoundary"},
            ),
        },
    ),
    settings: Settings = Depends(_settings),
) -> PlainTextResponse:
    """Generate SRT subtitles for the given text (same params as POST /tts)."""
    if len(body.text) > settings.max_text_length:
        raise HTTPException(
            status_code=422,
            detail=f"Text length exceeds maximum allowed ({settings.max_text_length} characters).",
        )
    voice, rate, volume, pitch, boundary = _tts_params_from_body(body, settings)
    try:
        srt = await tts_service.generate_srt(
            text=body.text,
            voice=voice,
            rate=rate,
            volume=volume,
            pitch=pitch,
            boundary=boundary,
        )
    except Exception as e:
        _logger.exception("SRT generation failed")
        raise HTTPException(
            status_code=500,
            detail="Subtitle generation failed. Please try again later.",
        ) from e
    return PlainTextResponse(
        content=srt or "",
        headers={"Content-Disposition": 'inline; filename="tts.srt"'},
    )
