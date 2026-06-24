# Testing Guide

This guide covers macOS-native validation for `tcube-tts`.

## Static Checks

After installing dependencies:

```sh
just check
```

This runs Ruff through `uvx` and compiles the Python service files with the service virtual environments.

## Service Smoke Tests

Run the API services in separate terminals:

```sh
just run-voxtral
just run-vietnamese
```

Check health:

```sh
just health
```

Generate samples:

```sh
just sample-voxtral
just sample-vietnamese
```

Listen to both files:

```sh
/usr/bin/open /tmp/tcube-voxtral.wav
/usr/bin/open /tmp/tcube-vietnamese.wav
```

The sample must be non-empty, intelligible, and appropriate for short child-facing prompts before it is considered useful.

If the HTTPS endpoints use a local CA, export `TCUBE_SPEECH_API_CA_CERT` before running the smoke tests.

## Gradio UIs

Optional manual UIs:

```sh
just run-voxtral-ui
just run-vietnamese-ui
```

Use these for quick listening and metrics, not as production dependencies.

## Pi Integration Check

When `tcube-pi-admin` is configured to talk to these workers, verify the exact HTTPS provider endpoints in [Endpoint Reference](endpoints.md) before generating a draft.

The Pi side should use an HTTPS URL and, when needed, `TCUBE_SPEECH_API_CA_CERT` for the local Mac certificate chain. Do not relax that to plain HTTP for the Pi integration path.
