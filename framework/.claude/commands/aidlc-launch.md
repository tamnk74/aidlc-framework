---
description: AI-DLC Phase 4 Launch. Carry merged work to users - collect the RC, assure it, plan data steps and the release, G4 and G5, roll out ring by ring, validate - stopping at each human step
argument-hint: "<NNN> [test|ops]"
disable-model-invocation: true
---

Phase 4 Launch for `$ARGUMENTS`. Each step is also its own command; this one runs them in order and stops where a
person must act. Kestrel's reading: the RC is the feature branch, the canary is the preview on 7421, production is
7420 after the fast-forward merge, then an optional `v*` image tag.

**test** (QA, `.claude/agents/aidlc-qa-agent.md`; the default until G4 is approved):
1. `/aidlc-rc <NNN>`: the manifest, entry criteria, draft release notes.
2. `/aidlc-assure <NNN>`: full suite on the RC, mutation re-check, the critic, gaps become tests.
3. `aidlc-test-execution` for the designed test cases → `aidlc-design-traceability` verify mode (UI only) →
   `aidlc-release-readiness`. Then: type `/aidlc-gate G4 <NNN>`.

**ops** (Operations, `.claude/agents/aidlc-ops-agent.md`; after G4):
4. `/aidlc-pipeline` if the release changes CI or the container; `/aidlc-migration <NNN>` for data steps.
5. `aidlc-observability-slo` only when the release adds a long-running operation; `aidlc-incident-response` for the
   runbooks; `/aidlc-release-plan <NNN>` (rings, signals, rollback) and `/aidlc-rollback <NNN> rehearse`.
6. `/aidlc-rollout <NNN> preview` and `/aidlc-smoke`. Then: type `/aidlc-gate G5 <NNN>`.
7. After G5 the owner asks for the merge: `/aidlc-rollout <NNN> main`, `/aidlc-smoke 7420 <NNN> main`.
8. `/aidlc-launch-check <NNN>`; `/aidlc-flags <NNN>`. Then Curate.

One skill per turn; ask before the next. QA judges from the spec, never from the code (R5). Never deploy, merge
unasked, restart the owner's instances or push a tag (R9).
