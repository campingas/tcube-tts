# tcube-tts

`tcube-tts` contains the macOS-native speech generation workers used by T-Cube content authoring.

The cube never waits on these services for child-facing playback. These workers generate draft audio for adult review; approved audio is later activated and played locally by `tcube-pi`.

Repo code and docs are licensed under Apache 2.0. Model weights and any bundled model assets keep their own upstream licenses and are documented separately in the service READMEs.

## Services

- [voxtral/](voxtral/): local Apple Silicon MLX server for `mlx-community/Voxtral-4B-TTS-2603-mlx-4bit`.
- [vietnamese-vits/](vietnamese-vits/): local Vietnamese VITS/Coqui fallback service for `multilingual-tts/VITS-OpenBible-Vietnamese`.
- Shared HTTPS front door: root `Caddyfile` with per-service fragments under `caddy/services/`.

API contract and transport rules are documented in [docs/developer/endpoints.md](docs/developer/endpoints.md).

## Requirements

- macOS on Apple Silicon is the current target.
- `uv`, `uvx`, and `just`.
- Enough free disk for model caches. Voxtral MLX downloads roughly 2.5 GB; Vietnamese VITS downloads roughly 1 GB.

Install tools:

```sh
brew install uv just
```

## Install

```sh
just install
```

Install one service only:

```sh
just install-voxtral
just install-vietnamese
```

## Run

Run the shared HTTPS front door in one terminal:

```sh
just run-caddy
```

Run each service in its own terminal:

```sh
just run-voxtral
just run-vietnamese
```

Optional Gradio UIs:

```sh
just run-voxtral-ui
just run-vietnamese-ui
```

Public HTTPS service endpoints:

- Voxtral API: `https://127.0.0.1:11445`
- Vietnamese VITS API: `https://127.0.0.1:11446`

Those public endpoints are terminated by Caddy and proxied to the local worker listeners.

Local developer UIs:

- Voxtral UI: Gradio default printed at startup
- Vietnamese VITS UI: localhost Gradio default

## Smoke Test

```sh
just health
just sample-voxtral
just sample-vietnamese
```

Listen to the generated files:

```sh
/usr/bin/open /tmp/tcube-voxtral.wav
/usr/bin/open /tmp/tcube-vietnamese.wav
```

If the HTTPS endpoints use a local CA, set `TCUBE_SPEECH_API_CA_CERT` before running the smoke tests.

## Repository Rules

- Use `uv` for virtual environments and dependency installation.
- Use `uvx` for one-off Python CLIs.
- Do not add Docker workflows to this repository.
- Do not commit model caches, generated outputs, `.env`, or virtual environments.
