---
name: aidlc-release-validation
description: QA and Operations skill, AI-DLC Phase 4 (Launch). Validate a release ring by ring with read-only smoke tests and health checks against a Kestrel instance the owner started (the RC, the preview on 7421, main on 7420, the image), covering the UI served, the session and version, the token and Host guards still refusing, key routes answering, and no secret in any response, then record the result with the release and say whether to widen or roll back. Use whenever the user asks for a smoke test, health check, post-deploy check, is the release working, validate the release, verify production, check the preview, or canary check, even if they only say "did it go out OK?".
---

# AI-DLC release validation

A release is done when it has been seen working where users run it, and that is written down. In Kestrel "production" is the owner's own instance, so validation runs against the instance the owner started for each ring, read-only, and records the result next to the release.

## Workflow

1. **Know the ring** (`aidlc-deployment-plan`, `references/kestrel-release-plan.md`): preview (7421, the RC branch, before G5), main (7420, after the merge), image (a container from the `v*` tag). The owner starts or restarts the instance. The AI never does (R9), and never touches 7420 or 7421 except to send the GET requests below.
2. **Get the token without exposing it.** Ask the owner to export it in their own terminal, `export KESTREL_SMOKE_TOKEN=<the part after #token=>`, or to run the script themselves. Never paste it into a command line, a file or this conversation.
3. **Run the smoke checks**:
   ```bash
   python3 .claude/skills/aidlc-release-validation/scripts/smoke.py --url http://127.0.0.1:7421 --ring preview \
     --paths /api/contexts /api/fleet --root NNN --record
   ```
   GET only, local only. It checks that the UI is served, the session answers with the version and the write mode, the token and Host guards refuse what they must, each route answers, and no response carries a secret. Add `--expect-read-only` when the ring runs `--read-only`. Pick `--paths` from the release's tickets: the routes and views they changed.
4. **Health by hand.** The owner opens the changed views and reads the console log for `level":"error"`. Write what they saw in `operations/release/validation.md` with the ring, the RC commit and the time.
5. **Decide.** All green: the plan's next ring. Any red: stop widening and run the plan's rollback (flag off, or the rehearsed revert); the owner runs it. A failure in the main ring is an incident (`aidlc-incident-response`).

## Rules

- The smoke checks never send a POST and never point at anything but 127.0.0.1. Cluster data the GET responses carry is not copied into files; only pass/fail and timings are recorded.
- Validation is recorded per ring and per RC commit; a new commit means a new run.
- When the release's flag is fully on and validated in the main ring, the flag's removal becomes a ticket (`aidlc-release-candidate`).
