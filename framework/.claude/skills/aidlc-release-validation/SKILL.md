---
name: aidlc-release-validation
description: QA and Operations skill, AI-DLC Phase 4 (Launch). Validate a release environment by environment with read-only smoke tests and health checks against the instance the owner or pipeline started (the RC, staging, production, the image), covering the app being served, the version, the auth and Host guards still refusing, key routes answering, and no secret in any response, then record the result with the release and say whether to widen or roll back. Use whenever the user asks for a smoke test, health check, post-deploy check, is the release working, validate the release, verify production, check staging, or canary check, even if they only say "did it go out OK?".
---

# AI-DLC release validation

A release is done when it has been seen working where users run it, and that is written down. Validation runs against the environment each step of the deployment plan names, read-only, and records the result next to the release.

## Workflow

1. **Know the environment** (`aidlc-deployment-plan`, and `references/<project>-release-plan.md` if the project ships one): the plan names the environments or rings (for example the RC build, staging, production) and the URL of each. People or the pipeline deploy and restart; the AI never does (R9), and sends only the GET requests below.
2. **Get the token without exposing it.** If the checks need one, ask the owner to export it in their own terminal under the variable named by `--token-env` (default `SMOKE_TOKEN`), or to run the script themselves. Never paste it into a command line, a file or this conversation.
3. **Run the smoke checks**:
   ```bash
   python3 .claude/skills/aidlc-release-validation/scripts/smoke.py --url https://staging.example.com --ring staging \
     --allow-remote --root NNN --record
   ```
   GET only. The checks (path, expected status, optional JSON key and value, whether the token is sent) come from `[smoke]` in `aidlc/config.toml` or a `--checks file.json`; with none configured it only fetches `/` and says "skipped: no checks configured". Every response is scanned for something that looks like a secret. Plain http is accepted only for localhost; any other host needs `--allow-remote`. Pick the checks from the release's tickets: the routes and views they changed, plus one that proves auth still refuses an anonymous call (`"status": 401` without `auth`).
4. **Health by hand.** The owner opens the changed screens and reads the application log for errors. Write what they saw in `operations/release/validation.md` with the environment, the RC commit and the time.
5. **Decide.** All green: the plan's next step. Any red: stop widening and run the plan's rollback (flag off, or the rehearsed revert); a person runs it. A failure in production is an incident (`aidlc-incident-response`).

## Rules

- The smoke checks never send a POST. Data the GET responses carry is not copied into files; only pass/fail and timings are recorded.
- Validation is recorded per environment and per RC commit; a new commit means a new run.
- When the release's flag is fully on and validated in production, the flag's removal becomes a ticket (`aidlc-release-candidate`).
