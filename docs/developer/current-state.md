# Current State

Last updated: 2026-06-23 (+07)

## Current Focus

- `tcube-tts` is organized as a standalone macOS-native repository.
- Docker, NVIDIA, generated outputs, caches, and local virtual environments are intentionally excluded.
- Tooling is limited to `uv`, `uvx`, and `just`.

## Implemented

- Voxtral MLX FastAPI server.
- Voxtral Gradio client UI for local/manual testing.
- Vietnamese VITS FastAPI server.
- Vietnamese VITS Gradio UI for local/manual testing.
- Shared Caddy HTTPS front door for the worker APIs.
- Root `Justfile` for install, run, health, samples, and checks.

## Known Limits

- Voxtral first request downloads and loads a large model.
- Vietnamese VITS voice style may sound narration-like because the model is OpenBible-trained.
- These services generate draft audio only; they do not activate child-facing content.
