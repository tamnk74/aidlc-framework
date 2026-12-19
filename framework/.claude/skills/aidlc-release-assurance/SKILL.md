---
name: aidlc-release-assurance
description: QA and Developer skill, AI-DLC Phase 4 (Launch), evidence for Gate G4. Run the full suite (baseline, integration, e2e, security scans) against the integrated release candidate, re-check mutation scores on the critical modules it touches, and dispatch a fresh-context critic to find acceptance criteria, module boundaries and safety rules no test covers; each gap becomes one new test, a failing one filed as a defect for Develop, a passing one kept. Use whenever the user says verify the release candidate, run everything, release assurance, regression on the RC, re-check mutation, what do the tests miss, or independent review of the release, even if they only say "is the integrated build really good?".
---

# AI-DLC release assurance

Each ticket passed its own tests at G3. The release candidate is the first time they all run together, on one commit, with the integration and browser suites that are too slow to run per ticket. Assurance proves the integrated build and looks for what the tickets' tests missed. It never fixes code: a gap becomes a test, and a failing test goes back to Develop.

## Workflow

1. **Check out the RC**, with no modified tracked files. Assurance is evidence about one commit.
2. **Run the suite**:
   ```bash
   python3 .claude/skills/aidlc-release-assurance/scripts/assurance_run.py --root NNN --mutation
   ```
   It runs what the range needs: the baseline and security-scan commands from `aidlc/config.toml` `[commands]` always; the integration command when server or test code changed; the e2e command when the UI or HTTP layer changed. With `--mutation` it re-runs the mutation gate on every critical module the release touches and lists **new** survivors, ones no ticket's Develop run had. Use `--dry-run` to show the plan first, and `--steps e2e` to re-run one step. These suites never touch real infrastructure, real third-party accounts or a person's running instances.
3. **Independent critic.** Dispatch `aidlc-release-critic-agent` in a fresh context with the feature folder, the manifest, the changed files and `Conversation language: <language>`. Save its report as `operations/release/critic.md`.
4. **Close each gap with one test** (from the critic, a new survivor, or a failed step that shows a missing case). Record it in `operations/release/gaps.md`:

   | ID | Gap | Test | Result | Outcome |
   |---|---|---|---|---|
   | RG-1 | US-002.3 not proven against a real database | `tests/orders.int.test.ts` | fails | DEF-0004 |
   | RG-2 | read-only mode on the new route | `tests/orders.routes.test.ts` | passes | kept |

   Write the new test only, never editing an existing test (R8). If it **fails**, log the defect for Develop (`aidlc-test-execution`) and do not fix the code here. If it **passes**, keep it: it tightens the gate that missed it. Add a line to `docs/aidlc/improvement-backlog.md` naming the Develop check that should have caught it.
5. **Check**: `python3 .claude/skills/aidlc-release-assurance/scripts/assurance_check.py --root NNN`. Then QA writes the release-readiness report (`aidlc-release-readiness`) for G4.

## Rules

- The result is tied to the RC's commit; any new commit (a gap test included) means a re-run.
- The safety rules in the project's CLAUDE.md (read-only modes, production guards, secret masking) are tested on the integrated build, not assumed from the tickets.
- Never restart the user's own running instances; the suites start their own servers.
