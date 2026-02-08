"""TTS API request and response models."""

from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


BoundaryType = Literal["WordBoundary", "SentenceBoundary"]


class TTSRequest(BaseModel):
    """
    Request body for text-to-speech synthesis and subtitles.

    Only **text** is required. All other fields are optional and use server defaults if omitted.
    Use GET /voices to discover valid **voice** ShortName values.
    Rate/volume/pitch format follows edge-tts: e.g. --rate=-50%%, --volume=-50%%, --pitch=-10Hz.
    """

    text: str = Field(
        ...,
        title="Text (required)",
        min_length=1,
        max_length=50_000,
        description="Text to synthesize. Length must not exceed MAX_TEXT_LENGTH (default 5000).",
        examples=["Hello, world!", "Welcome to the guide."],
    )
    voice: Optional[str] = Field(
        default=None,
        title="Voice (optional)",
        description="Voice ShortName from Microsoft Edge TTS. Use GET /voices to list. Omit for server default.",
        examples=["en-US-JennyNeural", "en-GB-SoniaNeural", "hi-IN-SwaraNeural"],
    )
    rate: Optional[str] = Field(
        default="+0%",
        title="Rate (optional)",
        description="Speech rate: +50%% faster, -20%% slower. Use --rate=-50%% style for negative values.",
        examples=["+0%", "-10%", "+20%"],
    )
    volume: Optional[str] = Field(
        default="+0%",
        title="Volume (optional)",
        description="Volume: +0%% default, -50%% quieter.",
        examples=["+0%", "-20%"],
    )
    pitch: Optional[str] = Field(
        default="+0Hz",
        title="Pitch (optional)",
        description="Pitch in Hz: +0Hz default, -10Hz lower, +5Hz higher.",
        examples=["+0Hz", "-5Hz", "+10Hz"],
    )
    boundary: Optional[BoundaryType] = Field(
        default="SentenceBoundary",
        title="Subtitle boundary (optional)",
        description="For subtitles: WordBoundary (per-word) or SentenceBoundary (per-sentence). Used when include_subtitles is true or when calling POST /tts/subtitles.",
        examples=["SentenceBoundary", "WordBoundary"],
    )
    include_subtitles: Optional[bool] = Field(
        default=False,
        title="Include subtitles (optional)",
        description="When true, response is multipart: first part MP3 audio, second part SRT file. One TTS stream is used for both.",
        examples=[False, True],
    )

    model_config = {
        "json_schema_extra": {
            "example": {"text": "Hello, world!"},
            "examples": [
                {"text": "Hello, world!"},
                {"text": "Welcome.", "voice": "en-GB-SoniaNeural", "rate": "-10%"},
                {
                    "text": "Example with all optional parameters.",
                    "voice": "en-US-JennyNeural",
                    "rate": "+0%",
                    "volume": "+0%",
                    "pitch": "+0Hz",
                    "boundary": "SentenceBoundary",
                },
            ],
        }
    }


class ErrorDetail(BaseModel):
    """Standard error response body for 4xx/5xx responses."""

    detail: str = Field(..., description="Human-readable error message.")


class VoiceOut(BaseModel):
    """Single voice entry in GET /voices response. Use ShortName as the `voice` in POST /tts."""

    ShortName: str = Field("", description="Voice identifier to use in TTS requests.")
    Gender: str = Field("", description="Voice gender (e.g. Female, Male).")
    Locale: str = Field("", description="Locale code (e.g. en-US, en-GB).")

    model_config = {"extra": "allow"}  # edge_tts returns more fields; allow them through

    @classmethod
    def from_voice_dict(cls, data: dict[str, Any]) -> "VoiceOut":
        """Build from edge_tts voice dict."""
        return cls(
            ShortName=data.get("ShortName", ""),
            Gender=data.get("Gender", ""),
            Locale=data.get("Locale", ""),
        )
