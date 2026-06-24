# Vietnamese VITS Service

Local Vietnamese VITS/Coqui TTS service using `multilingual-tts/VITS-OpenBible-Vietnamese`.

## Purpose

This is the Vietnamese-only fallback worker. It is simpler than F5/Parler-style approaches: no reference audio, no voice cloning, and no instruction prompt.

Tradeoff: the model is trained on OpenBible-style data, so the output may sound narration-like instead of warm and child-facing.

## Install

From repo root:

```sh
just install-vietnamese
```

This creates `.venv-vietnamese-vits` with `uv` and installs `vietnamese-vits/requirements.txt` with `uv pip`.

## Run API

```sh
just run-vietnamese
```

Run the shared HTTPS front door alongside it:

```sh
just run-caddy
```

Public HTTPS API:

```text
https://127.0.0.1:11446
```

Endpoints:

- `GET /health`
- `POST /v1/audio/speech`

Sample:

```sh
curl -fsS https://127.0.0.1:11446/v1/audio/speech \
  -H 'content-type: application/json' \
  -d '{"input":"Con vỗ tay nào, giỏi lắm!","response_format":"wav"}' \
  -o /tmp/tcube-vietnamese.wav
```

## Run UI

```sh
just run-vietnamese-ui
```

Open:

```text
localhost:7871
```

## Evaluation Prompts

- `Xin chào con, hôm nay con có vui không?`
- `Con vỗ tay nào, giỏi lắm!`
- `Con chỉ vào mũi của mình được không?`
- `Một lần nữa nhé, con làm tốt lắm.`
- `Chúc con buổi sáng vui vẻ.`

## Notes

- Model cache lives under `vietnamese-vits/.hf-cache`.
- Matplotlib cache lives under `vietnamese-vits/.matplotlib-cache`.
- Test outputs live under `vietnamese-vits/outputs`.

Set `TCUBE_SPEECH_API_CA_CERT` if the local certificate chain is not already trusted.
The public port is served by the root `Caddyfile` and proxied to the local worker on port `10111`.
