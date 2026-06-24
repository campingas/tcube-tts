from __future__ import annotations

import io
import json
import os
import time
import threading
import traceback
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any, Literal

import numpy as np
import psutil
import soundfile as sf
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field


MODEL_ID = os.getenv("VOXTRAL_MLX_MODEL", "mlx-community/Voxtral-4B-TTS-2603-mlx-4bit")
SAMPLE_RATE = int(os.getenv("VOXTRAL_MLX_SAMPLE_RATE", "24000"))
SERVER_PORT = int(os.getenv("VOXTRAL_MLX_PORT", "10110"))
IDLE_TIMEOUT_SECONDS = int(os.getenv("VOXTRAL_IDLE_TIMEOUT_SECONDS", "1500"))

VOICES = [
    "casual_female",
    "casual_male",
    "cheerful_female",
    "neutral_female",
    "neutral_male",
    "ar_male",
    "de_female",
    "de_male",
    "es_female",
    "es_male",
    "fr_female",
    "fr_male",
    "hi_female",
    "hi_male",
    "it_female",
    "it_male",
    "nl_female",
    "nl_male",
    "pt_female",
    "pt_male",
]

ResponseFormat = Literal["wav", "pcm", "flac", "mp3", "aac", "opus"]


class SpeechRequest(BaseModel):
    input: str = Field(min_length=1)
    model: str = MODEL_ID
    response_format: ResponseFormat = "wav"
    voice: str = "neutral_male"


@dataclass(frozen=True)
class ServerMetrics:
    model: str
    voice: str
    response_format: str
    text_characters: int
    generation_seconds: float
    audio_seconds: float | None
    real_time_factor: float | None
    output_bytes: int
    process_rss_mb: float


app = FastAPI(title="Voxtral MLX local speech server")
_model: Any | None = None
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
                "model": MODEL_ID,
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
    threading.Thread(target=_idle_monitor, name="voxtral-idle-monitor", daemon=True).start()


def _load_model() -> Any:
    global _model
    if _model is None:
        from mlx_audio.tts.utils import load

        started_at = time.perf_counter()
        _model = load(MODEL_ID)
        elapsed = time.perf_counter() - started_at
        print(f"Loaded {MODEL_ID} in {elapsed:.3f}s", flush=True)
    return _model


def _to_numpy_audio(audio: Any) -> np.ndarray:
    if hasattr(audio, "tolist"):
        audio = np.array(audio.tolist(), dtype=np.float32)
    else:
        audio = np.asarray(audio, dtype=np.float32)
    return np.squeeze(audio)


def _generate_audio(text: str, voice: str) -> np.ndarray:
    model = _load_model()
    chunks: list[np.ndarray] = []
    for result in model.generate(text=text, voice=voice):
        audio = getattr(result, "audio", None)
        if audio is None:
            continue
        chunks.append(_to_numpy_audio(audio))
    if not chunks:
        raise RuntimeError("MLX generation returned no audio chunks")
    return np.concatenate(chunks)


def _encode_audio(audio: np.ndarray, response_format: ResponseFormat) -> tuple[bytes, str]:
    if response_format == "pcm":
        clipped = np.clip(audio, -1.0, 1.0)
        pcm = (clipped * np.iinfo(np.int16).max).astype(np.int16)
        return pcm.tobytes(), "audio/pcm"

    buffer = io.BytesIO()
    format_map = {
        "wav": ("WAV", "audio/wav"),
        "flac": ("FLAC", "audio/flac"),
        "mp3": ("MP3", "audio/mpeg"),
        "aac": ("AAC", "audio/aac"),
        "opus": ("OGG", "audio/ogg"),
    }
    soundfile_format, media_type = format_map[response_format]
    sf.write(buffer, audio, SAMPLE_RATE, format=soundfile_format)
    return buffer.getvalue(), media_type


def _metrics_headers(metrics: ServerMetrics) -> dict[str, str]:
    return {
        "X-Voxtral-Metrics": json.dumps(asdict(metrics), separators=(",", ":")),
        "X-Voxtral-Model": metrics.model,
        "X-Voxtral-Generation-Seconds": str(metrics.generation_seconds),
        "X-Voxtral-RTF": "" if metrics.real_time_factor is None else str(metrics.real_time_factor),
    }


@app.get("/health")
def health() -> dict[str, Any]:
    model_loaded = _model is not None
    return {
        "status": "ready" if model_loaded else "starting",
        "ready": model_loaded,
        "model_loaded": model_loaded,
        "model": MODEL_ID,
        "sample_rate": SAMPLE_RATE,
        "voices": len(VOICES),
        "idle_timeout_seconds": IDLE_TIMEOUT_SECONDS,
        "seconds_since_last_activity": round(time.monotonic() - _last_activity_monotonic, 3),
        "last_activity_at": datetime.fromtimestamp(_last_activity_at, tz=timezone.utc).isoformat(),
    }


@app.get("/v1/audio/voices")
def voices() -> dict[str, list[str]]:
    return {"voices": VOICES}


@app.post("/v1/audio/speech")
def speech(request: SpeechRequest) -> Response:
    text = request.input.strip()
    if not text:
        raise HTTPException(status_code=400, detail="input must not be empty")
    if request.voice not in VOICES:
        raise HTTPException(status_code=400, detail=f"unsupported voice: {request.voice}")

    started_at = time.perf_counter()
    try:
        audio = _generate_audio(text, request.voice)
        encoded, media_type = _encode_audio(audio, request.response_format)
    except Exception as exc:
        error_traceback = traceback.format_exc()
        print(error_traceback, flush=True)
        raise HTTPException(
            status_code=500,
            detail={
                "message": f"speech generation failed: {exc}",
                "traceback": error_traceback,
            },
        ) from exc

    generation_seconds = time.perf_counter() - started_at
    audio_seconds = float(len(audio)) / float(SAMPLE_RATE) if len(audio) > 0 else None
    real_time_factor = None
    if audio_seconds and audio_seconds > 0:
        real_time_factor = generation_seconds / audio_seconds

    process = psutil.Process(os.getpid())
    metrics = ServerMetrics(
        model=MODEL_ID,
        voice=request.voice,
        response_format=request.response_format,
        text_characters=len(text),
        generation_seconds=round(generation_seconds, 3),
        audio_seconds=round(audio_seconds, 3) if audio_seconds is not None else None,
        real_time_factor=round(real_time_factor, 3) if real_time_factor is not None else None,
        output_bytes=len(encoded),
        process_rss_mb=round(process.memory_info().rss / 1024 / 1024, 1),
    )

    return Response(content=encoded, media_type=media_type, headers=_metrics_headers(metrics))


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=SERVER_PORT)
