# Architecture Guide

`tcube-tts` hosts local macOS speech generation workers for T-Cube.

## Runtime Split

`tcube-tts` owns:

- Voxtral MLX speech API.
- Vietnamese VITS speech API.
- Optional local Gradio test UIs.
- Local model caches and generated test outputs.

`tcube-pi` owns:

- Child-facing playback.
- Local admin API.
- Review and activation of generated drafts.
- Approved content storage.

`tcube-tts` is not a state authority. If a TTS request fails, existing approved cube content remains unchanged.

## Service APIs

The canonical endpoint reference lives in [Endpoint Reference](endpoints.md).

`tcube-pi-admin` is the client for these APIs. It sends HTTPS requests to the Mac-hosted speech workers, stores returned audio bytes as inactive drafts, and never blocks child-facing playback on the result.

When `tcube-pi` is configured with a speech-provider URL, the URL must use HTTPS. The service can load a custom CA certificate from `TCUBE_SPEECH_API_CA_CERT` so local Mac certificates can be trusted without weakening the transport requirement.

## Process Model

Run the worker processes as separate local HTTP listeners on the Mac, then front them with a shared local Caddy HTTPS layer. The Caddy layer is the public entrypoint for `tcube-pi-admin`; the worker listeners are private implementation details on `127.0.0.1`.

- Voxtral worker on `127.0.0.1:10110`, exposed publicly at `https://127.0.0.1:11445`.
- Vietnamese VITS worker on `127.0.0.1:10111`, exposed publicly at `https://127.0.0.1:11446`.
- Shared Caddy config at the repo root (`Caddyfile`) imports service fragments from `caddy/services/*.caddy`.

The worker processes still run locally on the Mac, but the integration path used by `tcube-pi-admin` is HTTPS and certificate-validated when the services are reached through Caddy-protected paths. Each service fragment declares one public HTTPS site block and reverse-proxies to the corresponding worker listener port.

Public service entrypoints are HTTPS on ports above `11444`, with Voxtral and Vietnamese VITS assigned sequentially. In the Pi Zero deployment, Caddy fronts the admin UI on the local network and the admin UI reaches `tcube-tts` through HTTPS.

Use `uv`-created virtual environments and `just` recipes. Do not require Docker.

## Worker Logic

Worker ports are reserved for local process-to-proxy traffic only. The current mapping is:

- Voxtral public HTTPS `11445` -> worker `10110`
- Vietnamese VITS public HTTPS `11446` -> worker `10111`

When adding a new worker:

1. Choose the next public HTTPS port above `11444` and a private worker port in the local worker range.
2. Add a `caddy/services/<service>.caddy` fragment that imports the shared Caddy rules and reverse-proxies to the worker listener.
3. Add or update the `just` recipe that starts the worker on its private port.
4. Update the endpoint reference and service README so the public URL stays the canonical integration target.

## Data Boundaries

Ignored local data:

- `.venv-*`
- `.hf-cache`
- `.matplotlib-cache`
- `outputs`
- `.env`

Generated audio in `outputs/` is test output unless copied into a reviewed content workflow.
