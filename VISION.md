# Vision — `tcube-tts`

`tcube-tts` exists to generate high-quality speech drafts for T-Cube content authoring on a local Mac. It is a background tool for human authors, not a runtime component of the product.

**The product contract is absolute:** child-facing cube behavior must be immediate, deterministic, local, and never blocked by AI or network calls. `tcube-tts` has no role in cube playback. Generated audio becomes child-facing only after a human reviews and activates it via `tcube-pi-admin`.

---

## Design Principles

**Authoring-only.** These services exist to help human authors produce and evaluate speech content. They are background workers. They may be slow, unavailable, restarted, or consuming significant RAM without affecting active cube playback in any way.

**Local and offline-first.** All inference runs on-device. No cloud TTS API calls, no model downloads at request time, no network dependency during generation, or with explicit opt-in.

**Demand-driven workers.** Services are not permanently resident. They are spawned on demand and shut down automatically after idle. This is the primary mechanism for managing RAM footprint across multiple large models on a shared machine.

**Opinionated model selection.** Prefer quantized, MLX-optimized models that run within the 36 GB target RAM envelope. Audio quality must be acceptable for child-facing educational content — but a model that exhausts RAM and crashes the host machine serves no one.

**Install and forget.** Once configured, `tcube-pi-admin` is the only thing that interacts with these services. There is no operator interface beyond health checks and the optional Gradio dev UI. The system should require no manual intervention during normal authoring workflows.

---

## Hardware Target

These services are designed to run on Apple Silicon machines with at least **36 GB unified memory**:

- MacBook Pro M1 / M2 / M3 / M4 / M5 (36 GB+)
- Mac Mini M2 Pro / M4 Pro or higher
- Mac Studio / Mac Pro (any configuration)

> ⚠️ **Memory warning:** If a model or service configuration requires more than 36 GB of unified memory, it must be clearly documented with a warning in its service README and in `docs/developer/architecture-guide.md`. Do not add such a service to the default startup set without explicit opt-in.

When multiple services are loaded simultaneously, their combined RAM footprint must be accounted for. The demand-driven lifecycle (see below) exists specifically to avoid concurrent model load unless required.

---

## Service Lifecycle

Services follow a **demand-driven** lifecycle to keep RAM usage bounded:

1. A service starts only when `tcube-pi-admin` (or a developer) requests it — either via a `POST /spawn` call to an always-on orchestrator, or via a `just start-<service>` recipe.
2. The service loads its model into memory and begins accepting requests.
3. If no request is received within **25 minutes**, the service shuts itself down and frees RAM.
4. `tcube-pi-admin` is responsible for triggering a spawn before making a speech request if the service is not already running. The health endpoint (`GET /health`) is the canonical way to check.

> **Open design decision:** the spawn trigger can be implemented as (a) a lightweight always-on orchestrator process that `tcube-pi-admin` calls to start workers, or (b) a `just start-<service>` recipe that `tcube-pi-admin` invokes over SSH or a local IPC mechanism. Option (a) is more robust — the spawner is always reachable — but adds a persistent process. This decision should be made and documented in `docs/developer/architecture-guide.md` before implementing spawn logic.

Services must log their shutdown reason (idle timeout vs. explicit stop vs. error) so that unexpected shutdowns are visible in the authoring workflow.

---

## Current Scope

| Service | Languages | Model type | Notes |
|---|---|---|---|
| Voxtral | EN, FR, ZH, ES, and others | LLM-based (Mistral) | Primary non-Vietnamese service |
| Vietnamese VITS | VI | VITS | Dedicated fallback for Vietnamese |

Both services expose OpenAI-compatible speech endpoints for straightforward integration with `tcube-pi-admin`.

Optional **Gradio UIs** are provided for manual listening and quality evaluation during authoring. These are development tools only — they are not product surfaces and must not be exposed beyond localhost.

---

## Language Roadmap

The current priority order for language support:

1. **Vietnamese** — primary language of the child audience; dedicated VITS service
2. **English** — content authoring and fallback covered by Voxtral
3. **French** — covered by Voxtral
4. **Spanish** — supported by Voxtral where voice quality is acceptable
5. **Chinese** —  Asia Motions operational language; covered by Voxtral lower priority

When adding a new language, evaluate whether an existing service covers it adequately before scaffolding a new worker. A new service is only warranted when voice quality for a language is materially better in a dedicated model.

---

## Audio Output Contract

All `POST /v1/audio/speech` responses must return audio in a format that `tcube-pi` can consume directly without transcoding:

- **Format:** WAV (preferred) or MP3
- **Sample rate:** 22 050 Hz, 24 000 Hz for Voxtral, or 44 100 Hz
- **Channels:** Mono
- **Bit depth:** 16-bit PCM for WAV

Voxtral's current 24 kHz output is acceptable for this repository and does not need to be normalized away.

If a model natively outputs a different format, the service is responsible for converting before returning bytes. Do not push format negotiation to the client.

---

## Model Selection Philosophy

When evaluating or adding a model:

- Prefer **MLX-optimized or quantized variants** (e.g. 4-bit, 8-bit) that fit within the 36 GB envelope
- A model that produces slightly lower quality but runs reliably is preferred over one that is marginally better but risks OOM on the target hardware
- Always document the model variant in use (repo, revision, quantization level) in the service README — not just the model family name
- Test on the lowest-spec target machine in the hardware list (36 GB MacBook Pro) before marking a model as supported

---

## Non-Goals

These are explicitly out of scope and must not be introduced:

- Child-facing runtime logic of any kind
- Raspberry Pi deployment or cross-compilation
- Docker or containerization
- Canonical content database ownership
- Direct activation of generated audio (activation is always a human action in `tcube-pi-admin`)
- Cloud TTS API calls or any network dependency for inference
- Any service that requires more than 36 GB RAM without an explicit warning and opt-in
