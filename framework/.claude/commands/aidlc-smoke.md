---
description: AI-DLC Phase 4 Launch, step 6. Smoke-test and health-check a running instance the owner started, read-only, and record the result with the release
argument-hint: "<port or url> [<NNN> <ring: preview|main|image>]"
disable-model-invocation: true
---

Validate the release at `$ARGUMENTS`, with the `aidlc-release-validation` skill.

1. The instance is one the owner started; do not start, stop or restart it. Ask the owner to
   export the smoke token (the environment variable named in `smoke.py`'s usage) in their terminal, or to run the command themselves.
   Never put the token in a command line, a file or this conversation.
2. Pick `--paths` from the release's tickets (the routes and views they changed; default `/api/contexts`).
3. `smoke.py --url http://127.0.0.1:<port> --ring <ring> --paths ... --root <NNN> --record`
   (`--expect-read-only` when the ring runs read-only). GET only, local only.
4. Ask the owner what they saw in the changed views and the console log; write it in
   `operations/release/validation.md` with the ring, RC commit and time. Green: the next ring. Red: stop and
   show the rollback (`/aidlc-rollback`).
