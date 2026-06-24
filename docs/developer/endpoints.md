# Endpoint Reference

This document is the canonical HTTPS API reference for the `tcube-tts` repo and its integration contract with `tcube-pi`.

## Transport Rules

- `tcube-pi-admin` talks to these services over HTTPS.
- The exchange is one-way: `tcube-tts` serves generated audio to `tcube-pi-admin`.
- `tcube-tts` does not call back into `tcube-pi`.
- `tcube-pi` rejects non-HTTPS speech-provider URLs.
- `TCUBE_SPEECH_API_CA_CERT` can be used on the Pi side to trust a local Mac certificate chain.
- Public service ports are assigned sequentially above `11444` and should not be documented or tested as plain HTTP URLs.
- The repo ships a shared `Caddyfile` that terminates HTTPS on the public ports and proxies to the local worker listeners.

## Voxtral

Base service:

```text
https://127.0.0.1:11445
```

Endpoints:

- `GET /health`
- `GET /v1/audio/voices`
- `POST /v1/audio/speech`

Purpose:

- `GET /health` reports the service/model state.
- `GET /v1/audio/voices` returns the supported preset voice list.
- `POST /v1/audio/speech` generates draft speech audio.

## Vietnamese VITS

Base service:

```text
https://127.0.0.1:11446
```

Endpoints:

- `GET /health`
- `POST /v1/audio/speech`

Purpose:

- `GET /health` reports the service/model state.
- `POST /v1/audio/speech` generates draft Vietnamese speech audio.

## Response Expectations

- Successful speech requests return audio bytes.
- Generated audio is a draft artifact until an adult reviews and activates it on the Pi.
- If a request fails, no approved cube content should change.
