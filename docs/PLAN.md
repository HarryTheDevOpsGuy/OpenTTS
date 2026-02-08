# Edge TTS FastAPI Backend – Plan and Architecture

This document captures the design and implementation plan for the OpenTTS FastAPI backend.

## Target architecture

```mermaid
flowchart LR
  subgraph client [Client]
    HTTP[HTTP Client]
  end
  subgraph app [opentts FastAPI app]
    Main[main.py]
    Router[tts router]
    Service[tts_service]
    Config[config]
  end
  subgraph ext [External]
    Edge[edge-tts / Bing TTS]
  end
  HTTP --> Main
  Main --> Router
  Router --> Service
  Service --> Edge
  Config --> Main
  Config --> Service
```

- **Single responsibility**: routers handle HTTP; the TTS service encapsulates edge_tts and SSL; config is env-driven.
- **Minimal libs**: FastAPI (with Pydantic), Uvicorn, edge-tts only.

## Project structure

```
opentts/
├── app/
│   ├── __init__.py
│   ├── main.py          # create_app(), lifespan, include_router
│   ├── config.py        # settings from env
│   ├── ssl_patch.py     # optional SSL patch for corporate proxy
│   ├── routers/
│   │   ├── __init__.py
│   │   └── tts.py       # GET /health, GET /voices, POST /tts
│   ├── services/
│   │   ├── __init__.py
│   │   └── tts_service.py  # list_voices(), generate_audio_bytes()
│   └── schemas/
│       ├── __init__.py
│       └── tts.py       # TTSRequest, VoiceOut
├── docs/
│   └── PLAN.md
├── pyproject.toml
├── README.md
└── main.py              # uvicorn entrypoint
```

## API

| Method | Path | Description | Response |
|--------|------|-------------|----------|
| GET | `/api/v1/health` | Liveness | `{"status": "ok"}` |
| GET | `/api/v1/voices` | List voices (optional `?locale=en-US`) | JSON list of voice objects |
| POST | `/api/v1/tts` | Synthesize text to speech | `audio/mpeg` (binary) or 422 if validation fails |

**POST /api/v1/tts** body (JSON):

- `text` (required, non-empty, max length from `MAX_TEXT_LENGTH`)
- `voice` (optional, default from `DEFAULT_VOICE`)
- `rate`, `volume`, `pitch` (optional, e.g. `+0%`, `+0Hz`)

Response: `Content-Type: audio/mpeg`, body = raw MP3 bytes.

## Implementation notes

1. **TTS service** – `list_voices(locale)` calls `edge_tts.list_voices()` and filters by locale. `generate_audio_bytes(...)` builds `edge_tts.Communicate`, iterates `async for chunk in communicate.stream()`, collects `chunk["data"]` where `chunk["type"] == "audio"`, returns `b"".join(chunks)`.
2. **Config** – `app/config.py` reads PORT, LOG_LEVEL, NO_SSL_VERIFY, CA_BUNDLE, DEFAULT_VOICE, MAX_TEXT_LENGTH from env via a small dataclass.
3. **SSL patch** – Applied once at app startup (lifespan) when NO_SSL_VERIFY or CA_BUNDLE is set; patches `ssl.create_default_context` so edge_tts uses the desired behavior.
4. **Routers** – Health returns JSON; voices returns list of dicts; TTS validates body with Pydantic, enforces max text length, returns `Response(content=bytes, media_type="audio/mpeg")`. On TTS failure, return 500 with a safe message and log full details server-side.
5. **App factory** – `create_app()` creates FastAPI with lifespan, adds CORS middleware, includes router under `/api/v1`.

## Design decisions

- **Minimal dependencies**: Only FastAPI, Uvicorn, and edge-tts. No pydantic-settings (config via `os.environ` and a dataclass), no auth or database in v1.
- **No auth in v1**: Edge TTS does not require an API key. Protect the service at a reverse proxy or add an API key later if needed.
- **SSL patch for enterprise**: edge_tts does not expose SSL options; patching `ssl.create_default_context` at startup allows use behind corporate proxies (e.g. Zscaler) via NO_SSL_VERIFY or CA_BUNDLE.
- **Async end-to-end**: All TTS and voice listing use async; the API stays non-blocking.
- **Input limits**: `MAX_TEXT_LENGTH` (default 5000) prevents abuse and oversized responses.
- **CORS**: Middleware allows all origins in v1; tighten with explicit origins when a specific frontend is known.
