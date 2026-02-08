# OpenTTS

Production-grade FastAPI backend for **Microsoft Edge TTS** (text-to-speech). Exposes health, list voices, synthesize, and subtitle endpoints with minimal dependencies, config-driven SSL support for corporate proxies, and a clear project structure. Built on [edge-tts](https://pypi.org/project/edge-tts/).

## Features

- **Health** – Liveness probe for orchestration and load balancers
- **Voices** – List all voices with optional filters (locale, gender), same as `edge-tts --list-voices`
- **TTS** – Synthesize text to MP3 with optional voice, rate, volume, pitch; optional **include_subtitles** returns multipart (MP3 + SRT) in one request
- **Subtitles** – Dedicated endpoint for SRT-only (same request body as TTS), same as `edge-tts --write-subtitles`
- **Play page** – Browser UI at `/play` to try voices and play audio (Swagger cannot play binary responses)
- **Config** – Environment-driven (port, default voice, max text length, SSL)
- **SSL** – Optional patch for corporate VPN/proxy (NO_SSL_VERIFY or CA_BUNDLE)

## Prerequisites

- Python 3.11+
- [uv](https://github.com/astral-sh/uv) (recommended) or pip
- Network access to Microsoft Edge TTS (speech.platform.bing.com)

## Install

From the project root:

```bash
uv sync
```

Or with pip:

```bash
pip install -e .
```

## Run

```bash
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Or use the entrypoint (reads PORT from env):

```bash
uv run python main.py
```

### Docker (Alpine)

The image is Alpine-based, runs as a **non-root user** (`appuser`), and includes a **HEALTHCHECK** on `/api/v1/health` for orchestration (Kubernetes, Docker, load balancers).

Build and run:

```bash
docker build -t opentts .
docker run -p 8000:8000 opentts
```

Override port or env (e.g. SSL or default voice):

```bash
docker run -p 9000:9000 -e PORT=9000 -e NO_SSL_VERIFY=0 opentts
```

For production with valid certificates, set `NO_SSL_VERIFY=0` (see [Environment variables](#environment-variables)).

| URL | Description |
|-----|-------------|
| **http://localhost:8000/docs** | Interactive API (Swagger UI) |
| **http://localhost:8000/redoc** | ReDoc API documentation |
| **http://localhost:8000/play** | Play page – generate and play TTS in the browser |
| **http://localhost:8000/api/v1/health** | Health check (liveness probe) |

**Docker Compose (optional)** – `docker-compose.yml`:

```yaml
services:
  opentts:
    build: .
    ports:
      - "8000:8000"
    environment:
      - PORT=8000
      - NO_SSL_VERIFY=0   # set to 0 in production with valid certs
```

**CI/CD (Docker Hub)** – The workflow in `.github/workflows/docker-build-push.yml` builds the image and pushes to Docker Hub on push to `main` and on version tags (`v*`, e.g. `v0.1.0`). Configure these repository **Secrets** (Settings → Secrets and variables → Actions):

| Secret | Description |
|--------|-------------|
| `DOCKERHUB_USERNAME` | Your Docker Hub username |
| `DOCKERHUB_TOKEN` | Docker Hub [Access Token](https://hub.docker.com/settings/security) (recommended over password) |

**Optional – clone a second private repo via SSH:** the workflow can checkout another private repository (e.g. for assets or config) into `private-repo/`. Set a **Variable** and a **Secret**:

| Where | Name | Description |
|-------|------|-------------|
| Variables | `PRIVATE_REPO` | Full repo path, e.g. `my-org/my-private-repo` |
| Secrets | `PRIVATE_REPO_SSH_KEY` | Private SSH key (PEM) that has read access to that repo. Create a [Deploy key](https://docs.github.com/en/authentication/connecting-to-github-with-ssh/managing-deploy-keys#adding-a-deploy-key) on the private repo and add the private key here. |

If `PRIVATE_REPO` is not set, the private-repo checkout step is skipped. The checkout action is [actions/checkout](https://github.com/marketplace/actions/checkout) with `ssh-key` and optional `ssh-known-hosts` for non-GitHub hosts.

Resulting image: `docker.io/<DOCKERHUB_USERNAME>/opentts` with tags `latest` (from `main`), `0.1.0` / `0.1` (from tag `v0.1.0`), and `sha-<short>` for traceability.

**Manual build (no cache):** Use the workflow **"Docker build and push (manual)"** (Actions tab → Run workflow). You can set the image tag (e.g. `latest`, `v0.1.0`); the image is built without cache and pushed as `<DOCKERHUB_USERNAME>/opentts:<tagname>`.

## Environment variables

| Variable | Description | Default |
|----------|-------------|---------|
| `PORT` | Server port | `8000` |
| `LOG_LEVEL` | Uvicorn log level | `info` |
| `NO_SSL_VERIFY` | Disable SSL verification (VPN/corporate proxy). Default `true` for dev; set `0` for production. | `true` |
| `CA_BUNDLE` | Path to custom CA bundle file | — |
| `DEFAULT_VOICE` | Default voice ShortName for TTS | `en-US-JennyNeural` |
| `MAX_TEXT_LENGTH` | Max characters per TTS request | `5000` |

SSL verification is **disabled by default** so the app works behind a VPN or corporate proxy. For production with valid certificates, set `NO_SSL_VERIFY=0`. Alternatively use `CA_BUNDLE=/path/to/ca-bundle.crt` with a custom CA.

## API summary

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/health` | Liveness check |
| GET | `/api/v1/voices` | List voices (query: `locale`, `gender`) |
| POST | `/api/v1/tts` | Synthesize to MP3 (or multipart MP3+SRT if `include_subtitles: true`) |
| POST | `/api/v1/tts/subtitles` | SRT subtitles only (same body as TTS) |

### Health

```bash
curl http://localhost:8000/api/v1/health
# {"status":"ok"}
```

### List voices

```bash
curl "http://localhost:8000/api/v1/voices"
curl "http://localhost:8000/api/v1/voices?locale=en-US"
curl "http://localhost:8000/api/v1/voices?gender=Female"
```

### Synthesize (TTS)

```bash
curl -X POST http://localhost:8000/api/v1/tts \
  -H "Content-Type: application/json" \
  -d '{"text": "Hello, world!"}' \
  --output out.mp3
```

With optional voice, rate, volume, pitch (format matches [edge-tts](https://pypi.org/project/edge-tts/): e.g. `--rate=-50%`, `--volume=-50%`, `--pitch=-10Hz`):

```bash
curl -X POST http://localhost:8000/api/v1/tts \
  -H "Content-Type: application/json" \
  -d '{"text": "Hello world", "voice": "en-US-GuyNeural", "rate": "-10%"}' \
  --output audio.mp3
```

**Optional: get audio and SRT in one request** — set `include_subtitles: true`; response is `multipart/mixed` (first part: MP3, second part: SRT). One TTS stream is used for both.

```bash
curl -X POST http://localhost:8000/api/v1/tts \
  -H "Content-Type: application/json" \
  -d '{"text": "Hello, world!", "include_subtitles": true}' \
  --output out.bin
# Parse the multipart response to extract tts.mp3 and tts.srt (e.g. with a script or multipart library).
```

**Saving and playback:** For audio-only responses, use `curl --output audio.mp3` to save. To **play in the browser**, use the **Play** page at **http://localhost:8000/play** (Swagger UI cannot play binary responses inline).

### Generate SRT subtitles

Same request body as TTS; returns SRT (text/plain):

```bash
curl -X POST http://localhost:8000/api/v1/tts/subtitles \
  -H "Content-Type: application/json" \
  -d '{"text": "Hello, world!"}' \
  --output out.srt
```

Use `"boundary": "WordBoundary"` for word-level cues, or `"SentenceBoundary"` (default) for sentence-level.

### Request body (POST /tts and POST /tts/subtitles)

| Field | Required | Description |
|-------|----------|-------------|
| `text` | Yes | Text to synthesize (max length: `MAX_TEXT_LENGTH`, default 5000) |
| `voice` | No | Voice ShortName from GET /voices (default: `DEFAULT_VOICE`) |
| `rate` | No | Speech rate, e.g. `+0%`, `-10%` |
| `volume` | No | Volume, e.g. `+0%`, `-20%` |
| `pitch` | No | Pitch in Hz, e.g. `+0Hz`, `-5Hz` |
| `boundary` | No | `SentenceBoundary` (default) or `WordBoundary` for subtitle granularity |
| `include_subtitles` | No | Only for POST /tts: `true` returns multipart (MP3 + SRT) |

## Testing

With the server running (e.g. `uv run uvicorn app.main:app --host 127.0.0.1 --port 8000`):

**Automated script** (recommended) – covers health, voices (all, locale, gender), TTS (audio, validation, max length), subtitles, and multipart (include_subtitles):

```bash
BASE_URL=http://127.0.0.1:8000 ./scripts/test_endpoints.sh
```

**Manual curl checks:**

```bash
# Health
curl -s http://127.0.0.1:8000/api/v1/health
# Expect: {"status":"ok"} and HTTP 200

# Voices (all and filtered)
curl -s "http://127.0.0.1:8000/api/v1/voices" | head -c 300
curl -s "http://127.0.0.1:8000/api/v1/voices?locale=en-US"
curl -s "http://127.0.0.1:8000/api/v1/voices?gender=Female"

# TTS – save MP3
curl -s -X POST http://127.0.0.1:8000/api/v1/tts -H "Content-Type: application/json" \
  -d '{"text":"Hello world"}' -o out.mp3
file out.mp3   # Expect: MPEG ADTS, layer III

# TTS with subtitles (multipart)
curl -s -X POST http://127.0.0.1:8000/api/v1/tts -H "Content-Type: application/json" \
  -d '{"text":"Hello!", "include_subtitles": true}' -o out.bin

# SRT only
curl -s -X POST http://127.0.0.1:8000/api/v1/tts/subtitles -H "Content-Type: application/json" \
  -d '{"text":"Hello, world!"}' -o out.srt

# Validation: empty text → 422
curl -s -X POST http://127.0.0.1:8000/api/v1/tts -H "Content-Type: application/json" -d '{"text":""}'
# Expect: 422 and validation error
```

## Project layout

```
opentts/
├── app/
│   ├── main.py           # create_app(), lifespan, /play route
│   ├── config.py         # settings from env
│   ├── ssl_patch.py      # optional SSL patch for edge_tts
│   ├── static/
│   │   └── play.html     # Play page (single-file HTML + script)
│   ├── routers/tts.py    # /health, /voices, /tts, /tts/subtitles
│   ├── services/tts_service.py
│   └── schemas/tts.py
├── .dockerignore
├── .github/workflows/
│   ├── docker-build-manual.yml   # manual dispatch, tag input, no cache
│   └── docker-build-push.yml    # on push to main / tags v*
├── .gitignore
├── docs/PLAN.md
├── Dockerfile
├── main.py               # uvicorn entrypoint
├── pyproject.toml
├── README.md
├── scripts/test_endpoints.sh
└── uv.lock               # lockfile for reproducible installs (uv)
```

## License

Use and modify as needed.
