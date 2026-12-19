---
name: aidlc-tech-debt
description: Operations, Architect and Product Owner skill, AI-DLC Phase 5 (Curate). Find technical debt from evidence rather than opinion and rank it by risk tier. The evidence is coverage gaps, server modules with no test, churn × size hotspots, untraced TODOs, lint suppressions, skipped tests, mutation survivors, rollout flags past their removal date, and ADRs left proposed. The person picks which items enter the improvement backlog, which feeds Analyze. Use whenever the user asks about tech debt, what to clean up, refactoring priorities, risky code, hotspots, what is untested, a debt review, or what to fix next before features, even if they only say "what's rotting?".
---

# AI-DLC technical debt

Debt is cheap to name and expensive to rank. Everyone has a list, and most lists are opinions. This skill builds the list from evidence the repo already holds and weights each item by the risk tier of its file. A gap in the tests of a payment or authorization guard outranks a gap in a chart helper. The person decides what is worth paying down. The scan only makes the choice informed.

## 1. Scan

```bash
<your coverage command>                                                # fresh coverage first (coverage/coverage-summary.json)
python3 .claude/skills/aidlc-tech-debt/scripts/debt_scan.py --out aidlc/curate/debt.md
```

Each item is `DEBT-n` with kind, location, evidence, tier and points, where points = base × tier:

| Kind | Evidence | Why it matters here |
|---|---|---|
| coverage | file under 80% lines (`coverage_roots`) | the guide's target. Tier 3 gaps are the safety contract untested |
| no-test | a file under `sibling_test_roots` without its sibling test | breaks test-alongside (CLAUDE.md), when the project uses it |
| hotspot | the top tenth by churn × size over `--days` | where change keeps landing, and where defects tend to come from |
| todo | TODO/FIXME without `T-`/`DEF-`/`US-` | debt nobody owns |
| lint-off | `eslint-disable` | a rule switched off |
| skipped | `it.skip` / `test.todo` | a check that is not running (R8) |
| survivor | surviving mutants in a recorded mutation run | code that tests run but do not check |
| flag | a rollout flag past its remove-by date | dead branches in the code |
| adr | an ADR `proposed` for more than 30 days | a decision nobody made |

Items the improvement backlog already names are marked `in backlog`.

## 2. Read it with the person

Go top-down, and for each item worth acting on agree:

- **what done looks like**, measurably: "`payments.ts` ≥ 85% lines and branches", "`handlers.ts` under 1,000 lines, split by area";
- **the lane** (`aidlc-workflow-status`):
  - a refactor with no behaviour change is a small change with `/aidlc-refactor`;
  - a missing test is a small change whose first task is the test;
  - a design question is an ADR (`aidlc-adr-records`).

Hotspots are not bugs. A large, busy file is a candidate to split only if changes in it keep conflicting or keep causing defects; check `learn_metrics.py` and the defects' files.

## 3. Feed Analyze

Add the chosen items to `docs/aidlc/improvement-backlog.md` with the `DEBT-n` evidence line, then re-rank. Only the person adds rows and sets the rank. The top items become intents (`/aidlc-new <item>`) and go through the normal pipeline. Debt work never skips tickets, tests or review because it is "only cleanup".

## Rules

- Never raise a coverage floor, or remove a lint suppression or a skip, without the test or fix that makes it true (R8). The coverage floors in the project's test configuration only go up.
- A Tier 3 file's debt is paid with a threat-model check and a line-by-line review, like any Tier 3 change.
