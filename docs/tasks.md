# Tasks

## Done

- [x] Align Voxtral and Vietnamese VITS docs to the HTTPS public service contract.
- [x] Assign Voxtral and Vietnamese VITS sequential public ports above `11444`.
- [x] Accept Voxtral's 24 kHz output as valid for this repo.
- [x] Add machine-readable health state for service readiness and model load.
- [x] Add idle shutdown behavior and explicit shutdown logging.
- [x] Repoint smoke recipes to the HTTPS-facing endpoints.
- [x] Keep the developer Gradio UIs scoped to localhost use.

## Next

- [ ] Run `just health`, `just sample-voxtral`, and `just sample-vietnamese` against the deployed HTTPS endpoints.
- [ ] Listen to the generated samples and confirm they are still acceptable for review workflows.
- [ ] Verify the idle shutdown path on real hardware and confirm the shutdown reason appears in logs.
- [ ] Keep this task list in sync with any future service additions or transport changes.
