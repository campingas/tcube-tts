# Voxtral MLX Service

Local Apple Silicon speech service for `mlx-community/Voxtral-4B-TTS-2603-mlx-4bit`.

## Purpose

Voxtral is the general-purpose local TTS worker for supported non-Vietnamese T-Cube languages. Generated speech remains a draft until reviewed and activated by an adult through the cube admin workflow.

## Install

From repo root:

```sh
just install-voxtral
```

This creates `.venv-voxtral-mlx` with `uv` and installs `voxtral/requirements.txt` with `uv pip`.

## Run API

```sh
just run-voxtral
```

Run the shared HTTPS front door alongside it:

```sh
just run-caddy
```

Public HTTPS API:

```text
https://127.0.0.1:11445
```

Endpoints:

- `GET /health`
- `GET /v1/audio/voices`
- `POST /v1/audio/speech`

Sample:

```sh
curl -fsS https://127.0.0.1:11445/v1/audio/speech \
  -H 'content-type: application/json' \
  -d '{"input":"Can you clap?","voice":"cheerful_female","response_format":"wav"}' \
  -o /tmp/tcube-voxtral.wav
```

Set `TCUBE_SPEECH_API_CA_CERT` if the local certificate chain is not already trusted.
The public port is served by the root `Caddyfile` and proxied to the local worker on port `10110`.

## Run UI

Start the API first, then:

```sh
just run-voxtral-ui
```

The UI can check health, list voices, generate speech, play/download output, and show request metrics.

## Notes

- Model cache lives under `voxtral/.hf-cache`.
- Test outputs live under `voxtral/outputs`.
- The model license is `cc-by-nc-4.0`; keep product use aligned with licensing.
- First model load can be slow.
