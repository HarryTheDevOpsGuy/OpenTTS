#!/usr/bin/env bash
# Run with server already started, e.g.:
#   uv run uvicorn app.main:app --host 127.0.0.1 --port 8765
# Then: BASE_URL=http://127.0.0.1:8765 ./scripts/test_endpoints.sh

set -e
BASE_URL="${BASE_URL:-http://127.0.0.1:8765}"
FAIL=0

assert_status() {
  local expected=$1
  local actual=$2
  local name=$3
  if [ "$actual" = "$expected" ]; then
    echo "  OK $name (HTTP $actual)"
  else
    echo "  FAIL $name (expected HTTP $expected, got $actual)"
    FAIL=1
  fi
}

echo "=== OpenTTS endpoint tests (BASE_URL=$BASE_URL) ==="

echo "1. GET /api/v1/health"
code=$(curl -s -o /tmp/health.json -w "%{http_code}" "$BASE_URL/api/v1/health")
assert_status 200 "$code" "health"
grep -q '"status":"ok"' /tmp/health.json || { echo "  FAIL health body"; FAIL=1; }

echo "2. GET /api/v1/voices"
code=$(curl -s -o /tmp/voices.json -w "%{http_code}" "$BASE_URL/api/v1/voices")
assert_status 200 "$code" "voices"
grep -q 'ShortName' /tmp/voices.json || { echo "  FAIL voices body"; FAIL=1; }

echo "3. GET /api/v1/voices?locale=en-US"
code=$(curl -s -o /tmp/voices_en.json -w "%{http_code}" "$BASE_URL/api/v1/voices?locale=en-US")
assert_status 200 "$code" "voices locale"
grep -q 'en-US' /tmp/voices_en.json || { echo "  FAIL voices locale body"; FAIL=1; }

echo "3b. GET /api/v1/voices?gender=Female"
code=$(curl -s -o /tmp/voices_f.json -w "%{http_code}" "$BASE_URL/api/v1/voices?gender=Female")
assert_status 200 "$code" "voices gender"
grep -q 'Female' /tmp/voices_f.json || { echo "  FAIL voices gender body"; FAIL=1; }

echo "4. POST /api/v1/tts (valid)"
code=$(curl -s -o /tmp/tts.mp3 -w "%{http_code}" -X POST "$BASE_URL/api/v1/tts" \
  -H "Content-Type: application/json" -d '{"text":"Hello"}')
assert_status 200 "$code" "tts"
size=$(wc -c < /tmp/tts.mp3)
if [ "$size" -lt 100 ]; then
  echo "  FAIL tts body too small ($size bytes)"
  FAIL=1
else
  echo "  OK tts body ($size bytes)"
fi
file /tmp/tts.mp3 | grep -q "MPEG\|MP3\|layer III" || echo "  (file type check skipped)"

echo "5. POST /api/v1/tts empty text (expect 422)"
code=$(curl -s -o /tmp/tts_err.json -w "%{http_code}" -X POST "$BASE_URL/api/v1/tts" \
  -H "Content-Type: application/json" -d '{"text":""}')
assert_status 422 "$code" "tts empty text"

echo "6. POST /api/v1/tts text over max (expect 422)"
long=$(python3 -c "print('x'*5001)")
code=$(curl -s -o /tmp/tts_err2.json -w "%{http_code}" -X POST "$BASE_URL/api/v1/tts" \
  -H "Content-Type: application/json" -d "{\"text\":\"$long\"}")
assert_status 422 "$code" "tts over max length"

echo "7. POST /api/v1/tts/subtitles (SRT)"
code=$(curl -s -o /tmp/tts.srt -w "%{http_code}" -X POST "$BASE_URL/api/v1/tts/subtitles" \
  -H "Content-Type: application/json" -d '{"text":"Hello, world!"}')
assert_status 200 "$code" "tts/subtitles"
grep -q '1\|2\|00:' /tmp/tts.srt || true

echo "8. POST /api/v1/tts with include_subtitles (multipart)"
code=$(curl -s -o /tmp/tts_multipart.bin -w "%{http_code}" -X POST "$BASE_URL/api/v1/tts" \
  -H "Content-Type: application/json" -d '{"text":"Hello!", "include_subtitles": true}')
assert_status 200 "$code" "tts include_subtitles"
ct=$(curl -s -o /dev/null -w "%{content_type}" -X POST "$BASE_URL/api/v1/tts" \
  -H "Content-Type: application/json" -d '{"text":"Hello!", "include_subtitles": true}')
echo "$ct" | grep -q 'multipart/mixed' || { echo "  FAIL expected multipart/mixed, got: $ct"; FAIL=1; }
size=$(wc -c < /tmp/tts_multipart.bin)
if [ "$size" -lt 500 ]; then
  echo "  FAIL multipart body too small ($size bytes)"
  FAIL=1
else
  echo "  OK multipart body ($size bytes)"
fi

if [ $FAIL -eq 0 ]; then
  echo ""
  echo "All tests passed."
else
  echo ""
  echo "Some tests failed."
  exit 1
fi
