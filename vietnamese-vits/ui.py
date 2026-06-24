from __future__ import annotations

import json
import os
import time
import uuid
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import gradio as gr
import numpy as np
import psutil
import soundfile as sf
from huggingface_hub import hf_hub_download


MODEL_ID = "multilingual-tts/VITS-OpenBible-Vietnamese"
OUTPUT_DIR = Path(os.getenv("VIETNAMESE_VITS_OUTPUT_DIR", "vietnamese-vits/outputs"))
HF_CACHE_DIR = os.getenv("HF_HOME", "vietnamese-vits/.hf-cache")

PROMPTS = [
    "Xin chào con, hôm nay con có vui không?",
    "Con vỗ tay nào, giỏi lắm!",
    "Con chỉ vào mũi của mình được không?",
    "Một lần nữa nhé, con làm tốt lắm.",
    "Chúc con buổi sáng vui vẻ.",
]


@dataclass(frozen=True)
class RunMetrics:
    model: str
    license: str
    text_characters: int
    request_seconds: float
    audio_seconds: float | None
    real_time_factor: float | None
    audio_peak: float | None
    audio_rms: float | None
    sample_rate: int
    output_bytes: int
    output_path: str
    process_rss_mb: float


_synthesizer: Any | None = None


def _download_model_files() -> tuple[str, str, str]:
    config_path = hf_hub_download(MODEL_ID, "config.json", cache_dir=HF_CACHE_DIR)
    checkpoint_path = hf_hub_download(MODEL_ID, "model_last.pth", cache_dir=HF_CACHE_DIR)
    speakers_path = hf_hub_download(MODEL_ID, "speakers.pth", cache_dir=HF_CACHE_DIR)
    return checkpoint_path, config_path, speakers_path


def _load_synthesizer() -> Any:
    global _synthesizer
    if _synthesizer is not None:
        return _synthesizer

    from TTS.utils.synthesizer import Synthesizer

    checkpoint_path, config_path, speakers_path = _download_model_files()
    print(f"Loading Coqui VITS model {MODEL_ID}", flush=True)
    _synthesizer = Synthesizer(
        tts_checkpoint=checkpoint_path,
        tts_config_path=config_path,
        tts_speakers_file=speakers_path,
        use_cuda=False,
    )
    return _synthesizer


def _write_wav(audio: np.ndarray, sample_rate: int) -> Path:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    output_path = OUTPUT_DIR / f"vietnamese-vits-{time.strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:8]}.wav"
    sf.write(output_path, audio, sample_rate)
    return output_path


def _sample_rate(synthesizer: Any) -> int:
    config = getattr(synthesizer, "tts_config", None)
    audio = getattr(config, "audio", None)
    sample_rate = getattr(audio, "sample_rate", None)
    return int(sample_rate or 22_050)


def synthesize(text: str) -> tuple[str, str]:
    normalized_text = text.strip()
    if not normalized_text:
        raise gr.Error("Enter Vietnamese text before generating speech.")

    started_at = time.perf_counter()
    try:
        synthesizer = _load_synthesizer()
        wav = synthesizer.tts(normalized_text, split_sentences=True)
    except Exception as exc:
        raise gr.Error(f"Vietnamese VITS synthesis failed: {exc}") from exc

    audio = np.asarray(wav, dtype=np.float32)
    sample_rate = _sample_rate(synthesizer)
    output_path = _write_wav(audio, sample_rate)
    request_seconds = time.perf_counter() - started_at
    audio_seconds = float(len(audio)) / float(sample_rate) if len(audio) > 0 else None
    real_time_factor = request_seconds / audio_seconds if audio_seconds and audio_seconds > 0 else None
    audio_peak = float(np.max(np.abs(audio))) if len(audio) > 0 else None
    audio_rms = float(np.sqrt(np.mean(np.square(audio)))) if len(audio) > 0 else None
    process = psutil.Process(os.getpid())
    metrics = RunMetrics(
        model=MODEL_ID,
        license="cc-by-sa-4.0",
        text_characters=len(normalized_text),
        request_seconds=round(request_seconds, 3),
        audio_seconds=round(audio_seconds, 3) if audio_seconds is not None else None,
        real_time_factor=round(real_time_factor, 3) if real_time_factor is not None else None,
        audio_peak=round(audio_peak, 6) if audio_peak is not None else None,
        audio_rms=round(audio_rms, 6) if audio_rms is not None else None,
        sample_rate=sample_rate,
        output_bytes=output_path.stat().st_size,
        output_path=str(output_path),
        process_rss_mb=round(process.memory_info().rss / 1024 / 1024, 1),
    )
    return str(output_path), json.dumps(asdict(metrics), indent=2, ensure_ascii=False)


def build_app() -> gr.Blocks:
    with gr.Blocks(title="Vietnamese VITS test bench") as demo:
        gr.Markdown("# Vietnamese VITS test bench")
        gr.Markdown(
            "`multilingual-tts/VITS-OpenBible-Vietnamese` is a simpler Coqui/VITS model. "
            "It does not clone voices, but it should be a more stable local intelligibility baseline than the F5/Parler experiments."
        )
        text = gr.Textbox(label="Vietnamese text", lines=4, value=PROMPTS[0])
        generate = gr.Button("Generate VITS speech", variant="primary")
        with gr.Row():
            audio = gr.Audio(label="Generated audio", type="filepath", autoplay=True)
            metrics = gr.Code(label="Run metrics", language="json")
        gr.Examples(examples=[[prompt] for prompt in PROMPTS], inputs=[text])
        gr.Markdown(
            "Tradeoff: this model is trained on OpenBible-style data, so voice style may be narration-like. "
            "Use this to test whether local Vietnamese TTS can be intelligible on the Mac before spending more time on F5."
        )
        generate.click(fn=synthesize, inputs=[text], outputs=[audio, metrics])
    return demo


if __name__ == "__main__":
    build_app().queue().launch(
        server_name="0.0.0.0",
        server_port=int(os.getenv("VIETNAMESE_VITS_PORT", "7871")),
        allowed_paths=[str(OUTPUT_DIR.resolve())],
    )
