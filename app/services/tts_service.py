"""
TTS service: wraps edge_tts for listing voices, generating audio, and SRT subtitles.
SSL patch must be applied at app startup when NO_SSL_VERIFY or CA_BUNDLE is set.
"""

import logging
from typing import Literal, Optional

import edge_tts
from edge_tts import SubMaker

_logger = logging.getLogger(__name__)

BoundaryType = Literal["WordBoundary", "SentenceBoundary"]


def _parse_rate(value: str) -> str:
    """Normalize rate string (e.g. +50%, -20%). Returns +0% for empty or invalid input."""
    if not value or not isinstance(value, str):
        return "+0%"
    value = value.strip()
    if not value:
        return "+0%"
    if not value.endswith("%"):
        value = value + "%"
    if value[0] not in ("+", "-"):
        value = "+" + value
    return value


def _parse_pitch(value: str) -> str:
    """Normalize pitch string (e.g. +0Hz, -10Hz). Returns +0Hz for empty or invalid input."""
    if not value or not isinstance(value, str):
        return "+0Hz"
    value = value.strip()
    if not value:
        return "+0Hz"
    if not value.upper().endswith("HZ"):
        value = value + "Hz"
    if value[0] not in ("+", "-"):
        value = "+" + value
    return value


async def list_voices(
    locale: Optional[str] = None,
    gender: Optional[str] = None,
) -> list[dict]:
    """Fetch available voices, optionally filtered by locale and/or gender (Female, Male)."""
    voices = await edge_tts.list_voices()
    if locale:
        locale_lower = locale.strip().lower()
        voices = [v for v in voices if (v.get("Locale") or "").lower() == locale_lower]
    if gender:
        g = gender.strip()
        if g:
            voices = [v for v in voices if (v.get("Gender") or "") == g]
    return voices


def _normalize_boundary(value: Optional[str]) -> BoundaryType:
    """Return WordBoundary or SentenceBoundary; default SentenceBoundary."""
    if not value or not isinstance(value, str):
        return "SentenceBoundary"
    v = value.strip()
    if v == "WordBoundary":
        return "WordBoundary"
    return "SentenceBoundary"


async def generate_audio_bytes(
    text: str,
    voice: str,
    rate: str = "+0%",
    volume: str = "+0%",
    pitch: str = "+0Hz",
    boundary: BoundaryType = "SentenceBoundary",
) -> bytes:
    """
    Generate speech from text and return MP3 bytes.
    Uses edge_tts.Communicate and streams audio chunks into a single buffer.
    """
    rate = _parse_rate(rate)
    volume = _parse_rate(volume)
    pitch = _parse_pitch(pitch)
    boundary = _normalize_boundary(boundary)
    communicate = edge_tts.Communicate(
        text=text,
        voice=voice,
        rate=rate,
        volume=volume,
        pitch=pitch,
        boundary=boundary,
    )
    chunks: list[bytes] = []
    async for chunk in communicate.stream():
        if chunk.get("type") == "audio" and chunk.get("data"):
            chunks.append(chunk["data"])
    return b"".join(chunks)


async def generate_srt(
    text: str,
    voice: str,
    rate: str = "+0%",
    volume: str = "+0%",
    pitch: str = "+0Hz",
    boundary: BoundaryType = "SentenceBoundary",
) -> str:
    """
    Generate SRT subtitles from the same TTS stream (WordBoundary or SentenceBoundary).
    Matches edge-tts --write-subtitles behavior.
    """
    rate = _parse_rate(rate)
    volume = _parse_rate(volume)
    pitch = _parse_pitch(pitch)
    boundary = _normalize_boundary(boundary)
    communicate = edge_tts.Communicate(
        text=text,
        voice=voice,
        rate=rate,
        volume=volume,
        pitch=pitch,
        boundary=boundary,
    )
    submaker = SubMaker()
    async for chunk in communicate.stream():
        if chunk.get("type") in ("WordBoundary", "SentenceBoundary"):
            submaker.feed(chunk)
    return submaker.get_srt()


async def generate_audio_and_srt(
    text: str,
    voice: str,
    rate: str = "+0%",
    volume: str = "+0%",
    pitch: str = "+0Hz",
    boundary: BoundaryType = "SentenceBoundary",
) -> tuple[bytes, str]:
    """
    Generate both MP3 audio and SRT subtitles in a single TTS stream pass.
    Returns (audio_bytes, srt_string).
    """
    rate = _parse_rate(rate)
    volume = _parse_rate(volume)
    pitch = _parse_pitch(pitch)
    boundary = _normalize_boundary(boundary)
    communicate = edge_tts.Communicate(
        text=text,
        voice=voice,
        rate=rate,
        volume=volume,
        pitch=pitch,
        boundary=boundary,
    )
    chunks: list[bytes] = []
    submaker = SubMaker()
    async for chunk in communicate.stream():
        if chunk.get("type") == "audio" and chunk.get("data"):
            chunks.append(chunk["data"])
        elif chunk.get("type") in ("WordBoundary", "SentenceBoundary"):
            submaker.feed(chunk)
    return b"".join(chunks), submaker.get_srt()
