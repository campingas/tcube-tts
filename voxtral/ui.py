from __future__ import annotations

import io
import json
import os
import time
import uuid
import base64
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import gradio as gr
import httpx
import psutil
import soundfile as sf


MODEL_ID = os.getenv("VOXTRAL_MODEL", "mistralai/Voxtral-4B-TTS-2603")
API_BASE = os.getenv("VOXTRAL_API_BASE", "https://127.0.0.1:11445/v1").rstrip("/")
API_KEY = os.getenv("VOXTRAL_API_KEY", "EMPTY")
MISTRAL_API_KEY = os.getenv("MISTRAL_API_KEY")
MISTRAL_TTS_MODEL = os.getenv("MISTRAL_TTS_MODEL", "voxtral-mini-tts-2603")
OUTPUT_DIR = Path(os.getenv("VOXTRAL_OUTPUT_DIR", "voxtral/outputs"))
REQUEST_TIMEOUT_SECONDS = float(os.getenv("VOXTRAL_REQUEST_TIMEOUT_SECONDS", "300"))
TLS_VERIFY = os.getenv("TCUBE_SPEECH_API_CA_CERT") or True

FALLBACK_VOICES = [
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

MISTRAL_PREDEFINED_VOICES = {
    "EN - Jane, Sarcasm": "gb_jane_sarcasm",
    "EN - Jane, Confused": "gb_jane_confused",
    "EN - Jane, Shameful": "gb_jane_shameful",
    "EN - Jane, Sad": "gb_jane_sad",
    "EN - Jane, Neutral": "gb_jane_neutral",
    "EN - Jane, Jealousy": "gb_jane_jealousy",
    "EN - Jane, Frustrated": "gb_jane_frustrated",
    "EN - Jane, Curious": "gb_jane_curious",
    "EN - Jane, Confident": "gb_jane_confident",
    "EN - Paul, Sad": "en_paul_sad",
    "EN - Paul, Neutral": "en_paul_neutral",
    "EN - Paul, Happy": "en_paul_happy",
    "EN - Paul, Frustrated": "en_paul_frustrated",
    "EN - Paul, Excited": "en_paul_excited",
    "EN - Paul, Confident": "en_paul_confident",
    "EN - Paul, Cheerful": "en_paul_cheerful",
    "EN - Paul, Angry": "en_paul_angry",
    "EN - Oliver, Neutral": "gb_oliver_neutral",
    "EN - Oliver, Sad": "gb_oliver_sad",
    "EN - Oliver, Excited": "gb_oliver_excited",
    "EN - Oliver, Curious": "gb_oliver_curious",
    "EN - Oliver, Confident": "gb_oliver_confident",
    "EN - Oliver, Cheerful": "gb_oliver_cheerful",
    "EN - Oliver, Angry": "gb_oliver_angry",
    "FR - Marie, Sad": "fr_marie_sad",
    "FR - Marie, Neutral": "fr_marie_neutral",
    "FR - Marie, Happy": "fr_marie_happy",
    "FR - Marie, Excited": "fr_marie_excited",
    "FR - Marie, Curious": "fr_marie_curious",
    "FR - Marie, Angry": "fr_marie_angry",
}


@dataclass(frozen=True)
class SpeechMetrics:
    model: str
    voice: str
    response_format: str
    text_characters: int
    http_status: int
    request_seconds: float
    first_audio_byte_seconds: float | None
    audio_seconds: float | None
    real_time_factor: float | None
    output_bytes: int
    output_path: str
    process_rss_mb: float


def _headers() -> dict[str, str]:
    return {"Authorization": f"Bearer {API_KEY}"}


def _health_url() -> str:
    if API_BASE.endswith("/v1"):
        return API_BASE[:-3] + "/health"
    return API_BASE + "/health"


def check_server() -> str:
    started_at = time.perf_counter()
    try:
        response = httpx.get(_health_url(), headers=_headers(), timeout=10.0, verify=TLS_VERIFY)
        elapsed = time.perf_counter() - started_at
        return f"HTTPS {response.status_code} from {_health_url()} in {elapsed:.3f}s"
    except Exception as exc:
        elapsed = time.perf_counter() - started_at
        return f"Server check failed after {elapsed:.3f}s: {exc}"


def fetch_voices() -> list[str]:
    try:
        response = httpx.get(
            f"{API_BASE}/audio/voices",
            headers=_headers(),
            timeout=20.0,
            verify=TLS_VERIFY,
        )
        response.raise_for_status()
        data = response.json()
        voices = data.get("voices", [])
        if isinstance(voices, list) and all(isinstance(voice, str) for voice in voices):
            return sorted(voices)
    except Exception:
        pass
    return FALLBACK_VOICES


def _audio_duration_seconds(audio_bytes: bytes) -> float | None:
    try:
        with sf.SoundFile(io.BytesIO(audio_bytes)) as audio_file:
            return float(audio_file.frames) / float(audio_file.samplerate)
    except Exception:
        return None


def _write_output(audio_bytes: bytes, response_format: str) -> Path:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    suffix = response_format.lower()
    output_path = OUTPUT_DIR / f"voxtral-{time.strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:8]}.{suffix}"
    output_path.write_bytes(audio_bytes)
    return output_path


def _mistral_client() -> Any:
    if not MISTRAL_API_KEY:
        raise gr.Error("Set MISTRAL_API_KEY before using hosted Mistral API voices or reference-audio customization.")
    try:
        from mistralai.client import Mistral
    except ImportError:
        from mistralai import Mistral
    return Mistral(api_key=MISTRAL_API_KEY)


def _mistral_audio_bytes(response: Any) -> bytes:
    audio_data = getattr(response, "audio_data", None)
    if not audio_data and isinstance(response, dict):
        audio_data = response.get("audio_data")
    if not audio_data:
        raise gr.Error("Mistral API response did not include audio_data.")
    return base64.b64decode(audio_data)


def _hosted_metrics(
    *,
    text: str,
    voice: str,
    response_format: str,
    started_at: float,
    audio_bytes: bytes,
    output_path: Path,
) -> str:
    request_seconds = time.perf_counter() - started_at
    audio_seconds = _audio_duration_seconds(audio_bytes)
    real_time_factor = request_seconds / audio_seconds if audio_seconds and audio_seconds > 0 else None
    process = psutil.Process(os.getpid())
    return json.dumps(
        {
            "hosted_mistral": {
                "model": MISTRAL_TTS_MODEL,
                "voice": voice,
                "response_format": response_format,
                "text_characters": len(text),
                "request_seconds": round(request_seconds, 3),
                "audio_seconds": round(audio_seconds, 3) if audio_seconds is not None else None,
                "real_time_factor": round(real_time_factor, 3) if real_time_factor is not None else None,
                "output_bytes": len(audio_bytes),
                "output_path": str(output_path),
                "process_rss_mb": round(process.memory_info().rss / 1024 / 1024, 1),
            }
        },
        indent=2,
    )


def synthesize_mistral_predefined(text: str, voice_label: str, response_format: str) -> tuple[str, str]:
    normalized_text = text.strip()
    if not normalized_text:
        raise gr.Error("Enter text before generating speech.")
    voice_id = MISTRAL_PREDEFINED_VOICES[voice_label]
    started_at = time.perf_counter()
    try:
        client = _mistral_client()
        response = client.audio.speech.complete(
            model=MISTRAL_TTS_MODEL,
            input=normalized_text,
            voice_id=voice_id,
            response_format=response_format,
        )
    except gr.Error:
        raise
    except Exception as exc:
        raise gr.Error(f"Mistral hosted TTS request failed: {exc}") from exc
    audio_bytes = _mistral_audio_bytes(response)
    output_path = _write_output(audio_bytes, response_format)
    return str(output_path), _hosted_metrics(
        text=normalized_text,
        voice=voice_id,
        response_format=response_format,
        started_at=started_at,
        audio_bytes=audio_bytes,
        output_path=output_path,
    )


def synthesize_mistral_reference(text: str, reference_audio_path: str | None, response_format: str) -> tuple[str, str]:
    normalized_text = text.strip()
    if not normalized_text:
        raise gr.Error("Enter text before generating speech.")
    if not reference_audio_path:
        raise gr.Error("Upload or record a reference audio file first.")
    reference_path = Path(reference_audio_path)
    if not reference_path.is_file():
        raise gr.Error(f"Reference audio not found: {reference_path}")
    started_at = time.perf_counter()
    try:
        client = _mistral_client()
        reference_b64 = base64.b64encode(reference_path.read_bytes()).decode("ascii")
        response = client.audio.speech.complete(
            model=MISTRAL_TTS_MODEL,
            input=normalized_text,
            ref_audio=reference_b64,
            response_format=response_format,
        )
    except gr.Error:
        raise
    except Exception as exc:
        raise gr.Error(f"Mistral hosted reference-audio TTS request failed: {exc}") from exc
    audio_bytes = _mistral_audio_bytes(response)
    output_path = _write_output(audio_bytes, response_format)
    return str(output_path), _hosted_metrics(
        text=normalized_text,
        voice=f"reference_audio:{reference_path.name}",
        response_format=response_format,
        started_at=started_at,
        audio_bytes=audio_bytes,
        output_path=output_path,
    )


def synthesize(text: str, voice: str, response_format: str) -> tuple[str, str]:
    normalized_text = text.strip()
    if not normalized_text:
        raise gr.Error("Enter text before generating speech.")

    payload: dict[str, Any] = {
        "input": normalized_text,
        "model": MODEL_ID,
        "response_format": response_format,
        "voice": voice,
    }

    started_at = time.perf_counter()
    first_audio_byte_seconds: float | None = None
    audio_bytes = bytearray()
    status_code = 0
    server_metrics: dict[str, Any] | None = None

    try:
        with httpx.Client(timeout=REQUEST_TIMEOUT_SECONDS, verify=TLS_VERIFY) as client:
            with client.stream(
                "POST",
                f"{API_BASE}/audio/speech",
                headers=_headers(),
                json=payload,
            ) as response:
                status_code = response.status_code
                if response.is_error:
                    error_body = response.read().decode("utf-8", errors="replace")[:1_000]
                    raise gr.Error(f"Voxtral API returned HTTP {response.status_code}: {error_body}")
                response.raise_for_status()
                raw_server_metrics = response.headers.get("X-Voxtral-Metrics")
                if raw_server_metrics:
                    try:
                        server_metrics = json.loads(raw_server_metrics)
                    except json.JSONDecodeError:
                        server_metrics = {"raw": raw_server_metrics}
                for chunk in response.iter_bytes():
                    if chunk:
                        if first_audio_byte_seconds is None:
                            first_audio_byte_seconds = time.perf_counter() - started_at
                        audio_bytes.extend(chunk)
    except Exception as exc:
        if isinstance(exc, gr.Error):
            raise
        raise gr.Error(f"Voxtral request failed: {exc}") from exc

    request_seconds = time.perf_counter() - started_at
    output_path = _write_output(bytes(audio_bytes), response_format)
    audio_seconds = _audio_duration_seconds(bytes(audio_bytes))
    real_time_factor = None
    if audio_seconds and audio_seconds > 0:
        real_time_factor = request_seconds / audio_seconds

    process = psutil.Process(os.getpid())
    metrics = SpeechMetrics(
        model=MODEL_ID,
        voice=voice,
        response_format=response_format,
        text_characters=len(normalized_text),
        http_status=status_code,
        request_seconds=round(request_seconds, 3),
        first_audio_byte_seconds=round(first_audio_byte_seconds, 3)
        if first_audio_byte_seconds is not None
        else None,
        audio_seconds=round(audio_seconds, 3) if audio_seconds is not None else None,
        real_time_factor=round(real_time_factor, 3) if real_time_factor is not None else None,
        output_bytes=len(audio_bytes),
        output_path=str(output_path),
        process_rss_mb=round(process.memory_info().rss / 1024 / 1024, 1),
    )

    return str(output_path), json.dumps(
        {
            "client": asdict(metrics),
            "server": server_metrics,
        },
        indent=2,
    )


def refresh_voice_dropdown() -> gr.Dropdown:
    voices = fetch_voices()
    default_voice = "neutral_male" if "neutral_male" in voices else voices[0]
    return gr.Dropdown(choices=voices, value=default_voice)


def build_app() -> gr.Blocks:
    voices = fetch_voices()
    default_voice = "neutral_male" if "neutral_male" in voices else voices[0]

    with gr.Blocks(title="Voxtral 4B TTS test bench") as demo:
        gr.Markdown(
            "# Voxtral 4B TTS test bench\n"
            "Standalone test UI for local open-weight Voxtral MLX and optional hosted Mistral Voxtral API testing."
        )
        gr.Markdown(
            "Local MLX uses `mlx-community/Voxtral-4B-TTS-2603-mlx-4bit` through your native server. "
            "Hosted Mistral voices/customization use `voxtral-mini-tts-2603` and require `MISTRAL_API_KEY`."
        )

        with gr.Tabs():
            with gr.TabItem("Local MLX open weights"):
                with gr.Row():
                    server_status = gr.Textbox(label="Server status", value=check_server(), interactive=False)
                    refresh_status = gr.Button("Check server")

                with gr.Row():
                    voice = gr.Dropdown(choices=voices, value=default_voice, label="Voice")
                    response_format = gr.Dropdown(
                        choices=["wav", "mp3", "flac", "opus", "aac", "pcm"],
                        value="wav",
                        label="Response format",
                    )
                    refresh_voices = gr.Button("Refresh voices")

                text = gr.Textbox(
                    label="Text",
                    lines=5,
                    value="Hello. This is a local Voxtral voice generation latency test for T-Cube.",
                )
                generate = gr.Button("Generate local speech", variant="primary")

                with gr.Row():
                    audio = gr.Audio(label="Generated speech", type="filepath", autoplay=True)
                    metrics = gr.Code(label="Run metrics", language="json")

                gr.Markdown(
                    f"Configured local API base: `{API_BASE}`  \n"
                    f"Configured local model: `{MODEL_ID}`  \n"
                    "Generated files are saved in the container output volume."
                )

                refresh_status.click(fn=check_server, outputs=server_status)
                refresh_voices.click(fn=refresh_voice_dropdown, outputs=voice)
                generate.click(fn=synthesize, inputs=[text, voice, response_format], outputs=[audio, metrics])

            with gr.TabItem("Hosted Mistral predefined voices"):
                hosted_text = gr.Textbox(
                    label="Enter text to synthesize",
                    lines=5,
                    value="Welcome to our AI demonstration. Let me show you how this works.",
                )
                with gr.Row():
                    hosted_voice = gr.Dropdown(
                        label="Select a predefined voice",
                        choices=list(MISTRAL_PREDEFINED_VOICES.keys()),
                        value="EN - Jane, Curious",
                    )
                    hosted_format = gr.Dropdown(
                        choices=["wav", "mp3", "flac", "opus", "aac", "pcm"],
                        value="wav",
                        label="Response format",
                    )
                hosted_generate = gr.Button("Generate hosted Mistral speech", variant="primary")
                with gr.Row():
                    hosted_audio = gr.Audio(label="Generated audio", type="filepath", autoplay=True)
                    hosted_metrics = gr.Code(label="Run metrics", language="json")
                gr.Markdown("Requires `MISTRAL_API_KEY` in the UI container environment.")
                hosted_generate.click(
                    fn=synthesize_mistral_predefined,
                    inputs=[hosted_text, hosted_voice, hosted_format],
                    outputs=[hosted_audio, hosted_metrics],
                )

            with gr.TabItem("Hosted Mistral reference audio"):
                reference_text = gr.Textbox(
                    label="Enter text to synthesize",
                    lines=5,
                    value="I just tried the new chocolate cake at that bakery downtown. It was absolutely divine.",
                )
                with gr.Row():
                    reference_audio = gr.Audio(
                        label="Upload or record reference audio, recommended 5s-30s",
                        type="filepath",
                        sources=["upload", "microphone"],
                    )
                    reference_format = gr.Dropdown(
                        choices=["wav", "mp3", "flac", "opus", "aac", "pcm"],
                        value="wav",
                        label="Response format",
                    )
                reference_generate = gr.Button("Generate from reference audio", variant="primary")
                with gr.Row():
                    reference_output = gr.Audio(label="Generated audio", type="filepath", autoplay=True)
                    reference_metrics = gr.Code(label="Run metrics", language="json")
                gr.Markdown("Requires `MISTRAL_API_KEY`. This calls hosted Mistral `ref_audio`; it is not local/offline inference.")
                reference_generate.click(
                    fn=synthesize_mistral_reference,
                    inputs=[reference_text, reference_audio, reference_format],
                    outputs=[reference_output, reference_metrics],
                )

    return demo


if __name__ == "__main__":
    build_app().launch(
        server_name="0.0.0.0",
        server_port=7860,
        allowed_paths=[str(OUTPUT_DIR)],
    )
