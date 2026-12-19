---
description: AI-DLC Phase 4 Launch, step 2. Run the full suite on the release candidate, re-check mutation on critical modules, and have a fresh critic find what no test covers; each gap becomes one test
argument-hint: "<NNN> [--steps baseline,test_int,e2e,scans]"
disable-model-invocation: true
---

Release assurance for `$ARGUMENTS`, as QA (`.claude/agents/aidlc-qa-agent.md`), with the `aidlc-release-assurance` skill.

1. The RC must be checked out with no modified tracked files. Show the plan first:
   `assurance_run.py --root <NNN> --mutation --dry-run`, then run it without `--dry-run`. integration and e2e use the
   project's disposable test environment; nothing touches real systems or the owner's instances.
2. Dispatch `aidlc-release-critic-agent` (fresh context) with the feature folder, the manifest, the changed files
   and `Conversation language: <the language of this conversation>`. Save its report as `operations/release/critic.md`.
3. For each gap (critic finding, new mutation survivor, failed step that shows a missing case): write ONE new test,
   never edit an existing one (R8), run it, and record it in `operations/release/gaps.md` (RG-n). Fails: log
   `DEF-nnnn` for Develop (`aidlc-test-execution`); do not fix the code. Passes: `kept`, plus a line in
   `docs/aidlc/improvement-backlog.md` naming the Develop check that missed it.
4. A committed gap test changes the RC: re-run step 1. Then `assurance_check.py --root <NNN>`.
   Next: `aidlc-release-readiness` and `/aidlc-gate G4 <NNN>`.
