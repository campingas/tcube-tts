# Agent Instructions

This repository owns macOS-native LLM-based TTS (text-to-speech) worker services for T-Cube speech generation. Services run locally on Apple Silicon, expose HTTPS APIs, and support multilingual output including Vietnamese, English, French, Chinese, and Spanish.

---

## Session Start

Before touching any code, orient yourself:

1. Read `README.md`
2. Read `VISION.md`
3. Read `docs/developer/architecture-guide.md`
4. Read `docs/developer/testing-guide.md`
5. Read `docs/developer/endpoints.md` — this is the canonical API contract between `tcube-tts` and `tcube-pi`
6. Run `git status` — note any uncommitted changes or untracked files
7. Inspect the specific service file(s) relevant to your task before editing

---

## Scope

This repository is strictly scoped to Mac-hosted TTS workers.

Do not add:
- Docker workflows
- Admin UI or frontend assets
- Content database ownership or migrations

**API exposure rule:** All services must be exposed over HTTPS on ports above `11444`, incrementing for each new service (e.g. Voxtral at `11445`, Vietnamese VITS at `11446`, then upward). Do not document or test plain HTTP as the public transport path.

---

## Python Tooling

Use `uv` for all environment and dependency management.

| Task | Command |
|---|---|
| Create virtual environment | `uv venv` |
| Install dependencies | `uv pip install -r requirements.txt` |
| Add a dependency | `uv add <package>` |
| Run a one-off CLI tool | `uvx <tool>` |

Do not use:
- `python -m venv`
- `pip install` (bare)
- `conda` or `poetry`

Never commit:
- Virtual environments (`/.venv`, `/venv`)
- Model caches (e.g. `~/.cache/huggingface`, `~/.cache/mlx`)
- Generated audio output files
- `.env` files or any secrets

---

## Task Runner

Use `just` for all documented workflows. Do not introduce `make` or Makefiles.

- Prefer existing root `Justfile` recipes over ad hoc shell commands
- If a workflow doesn't have a recipe yet and you're asked to create one, add it to the root `Justfile`
- Check available recipes with `just --list` before running ad hoc commands

---

## Validation

After any service change, run the base checks first:

```sh
just check
```

When model dependencies are installed and services are running locally, run the full suite:

```sh
just health
just sample-voxtral
just sample-vietnamese
```

**Audio quality is not optional to verify.** Listen to the generated samples before stating that speech quality is acceptable. Do not claim success based on exit codes alone.

If a sample sounds degraded or wrong:
- Check model load logs for quantization warnings
- Verify the correct model variant is loaded (not a fallback)
- Confirm the voice/speaker ID is valid for the target language

---

## Endpoint Contract

`docs/developer/endpoints.md` is the canonical API reference and integration contract between `tcube-tts` and `tcube-pi-admin`. It defines the transport rules, per-service base URLs, and the meaning of each route.

**All new services must conform to the schema already established there.** Do not invent new route shapes, response formats, or transport rules — extend the existing pattern.

### Required routes

Every TTS service must implement these two routes at minimum:

| Route | Purpose |
|---|---|
| `GET /health` | Reports service and model load state. Must return a machine-readable status (not just HTTP 200). |
| `POST /v1/audio/speech` | Generates audio from a text payload. Returns raw audio bytes on success. |

Add `GET /v1/audio/voices` if the service supports multiple preset voices or speakers (see Voxtral as the reference).

### Transport rules (do not violate)

- All services are called over HTTPS — `tcube-pi` rejects non-HTTPS speech-provider URLs
- `tcube-tts` is the server; it does not call back into `tcube-pi`
- Successful speech responses return audio bytes directly
- On failure, return an appropriate HTTP error — no partial or silent failures that could corrupt approved cube content

### Updating `endpoints.md`

When adding or modifying a service, update `docs/developer/endpoints.md` in the same PR/commit. The entry must follow the existing format exactly:

```markdown
## <Service Name>
Base service:
\`\`\`text
https://127.0.0.1:<port>
\`\`\`
Endpoints:
- `GET /health`
- `POST /v1/audio/speech`
Purpose:
- `GET /health` reports the service/model state.
- `POST /v1/audio/speech` generates draft <language> speech audio.
```

Do not change the transport rules section or modify existing service entries unless explicitly asked.

---

## Adding a New Service

Follow this checklist when scaffolding a new TTS worker:

- [ ] Choose the next available port above `11444`; confirm it doesn't conflict with existing entries in `endpoints.md`
- [ ] Implement `GET /health` and `POST /v1/audio/speech` at minimum
- [ ] Add `GET /v1/audio/voices` if the service supports multiple voice presets
- [ ] Add HTTPS termination (via existing reverse proxy or Caddy config)
- [ ] Add the service entry to `docs/developer/endpoints.md` following the established format
- [ ] Register a `just health-<service>` and `just sample-<service>` recipe
- [ ] Document the service in `docs/developer/architecture-guide.md`
- [ ] Add the service to `README.md` under the services table

---

## Commits

- Do not commit unless explicitly asked
- Use [Conventional Commits](https://www.conventionalcommits.org/) format when committing:
  - `feat:`, `fix:`, `chore:`, `docs:`, `refactor:`, `test:`
- Do not include agent branding, tool names, or co-authorship metadata in commit messages
- Keep commit scope tight — one logical change per commit
