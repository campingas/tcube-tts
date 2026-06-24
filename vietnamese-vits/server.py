from __future__ import annotations

import json
import os
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field

import ui as vits_ui


SERVER_PORT = int(os.getenv("VIETNAMESE_VITS_API_PORT", "10111"))
IDLE_TIMEOUT_SECONDS = int(os.getenv("VIETNAMESE_VITS_IDLE_TIMEOUT_SECONDS", "1500"))

ResponseFormat = Literal["wav"]


class SpeechRequest(BaseModel):
    input: str = Field(min_length=1)
    response_format: ResponseFormat = "wav"


app = FastAPI(title="Vietnamese VITS speech server")
_started_at = time.time()
_last_activity_at = _started_at
_last_activity_monotonic = time.monotonic()
_shutdown_event = threading.Event()


def _mark_activity() -> None:
    global _last_activity_at, _last_activity_monotonic
    _last_activity_at = time.time()
    _last_activity_monotonic = time.monotonic()


def _shutdown(reason: str) -> None:
    if _shutdown_event.is_set():
        return
    _shutdown_event.set()
    print(
        json.dumps(
            {
                "event": "shutdown",
                "reason": reason,
                "model": vits_ui.MODEL_ID,
                "idle_timeout_seconds": IDLE_TIMEOUT_SECONDS,
                "uptime_seconds": round(time.time() - _started_at, 3),
            },
            separators=(",", ":"),
        ),
        flush=True,
    )
    os._exit(0)


def _idle_monitor() -> None:
    while not _shutdown_event.is_set():
        if time.monotonic() - _last_activity_monotonic >= IDLE_TIMEOUT_SECONDS:
            _shutdown("idle_timeout")
            return
        time.sleep(5)


@app.middleware("http")
async def _track_activity(request: Request, call_next):
    _mark_activity()
    return await call_next(request)


@app.on_event("startup")
def _start_idle_monitor() -> None:
    _mark_activity()
    threading.Thread(target=_idle_monitor, name="vietnamese-vits-idle-monitor", daemon=True).start()


@app.get("/health")
def health() -> dict[str, Any]:
    loaded = vits_ui._synthesizer is not None
    sample_rate = vits_ui._sample_rate(vits_ui._synthesizer) if loaded else None
    return {
        "status": "ready" if loaded else "starting",
        "ready": loaded,
        "model_loaded": loaded,
        "model": vits_ui.MODEL_ID,
        "license": "cc-by-sa-4.0",
        "sample_rate": sample_rate,
        "idle_timeout_seconds": IDLE_TIMEOUT_SECONDS,
        "seconds_since_last_activity": round(time.monotonic() - _last_activity_monotonic, 3),
        "last_activity_at": datetime.fromtimestamp(_last_activity_at, tz=timezone.utc).isoformat(),
    }


@app.post("/v1/audio/speech")
def speech(request: SpeechRequest) -> Response:
    text = request.input.strip()
    if not text:
        raise HTTPException(status_code=400, detail="input must not be empty")
    try:
        output_path, _metrics = vits_ui.synthesize(text)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"speech generation failed: {exc}") from exc

    audio_path = Path(output_path)
    if not audio_path.is_file():
        raise HTTPException(status_code=500, detail=f"generated audio not found: {audio_path}")
    return Response(content=audio_path.read_bytes(), media_type="audio/wav")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=SERVER_PORT)
