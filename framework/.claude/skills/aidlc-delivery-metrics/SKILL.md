---
name: aidlc-delivery-metrics
description: Operations and Product Owner skill, AI-DLC Phase 4 (Launch) and Phase 5 (Curate). Measure delivery from git history and the AI-DLC records, covering deployment frequency, change failure rate (strict and loose, labelled), mutation score per critical module, and cycle time from ticket to production, then read the trend and name the bottleneck. Use whenever the user asks how often do we ship, DORA metrics, change failure rate, lead time, cycle time, mutation score trend, are agents making us faster, delivery metrics, or what slows releases, even if they only say "how are we doing?".
---

# AI-DLC delivery metrics

Launch is where most delivery data starts. Four numbers show whether more agent-written code means more delivered value, or only more change:

| Metric | What it tells you |
|---|---|
| **Deployment frequency** | How often the team ships, apart from how much code it writes. Flat frequency while output rises means a queue. |
| **Change failure rate** | The share of releases that needed a revert or a fix. It should hold flat or fall as agents take on more work. |
| **Mutation score** | Test quality on the modules that matter, so a coverage figure cannot hide untested guard logic. |
| **Cycle time, ticket to production** | The whole path. Slow pipelines and waiting approvals show up as its long tail (the 90th percentile). |

**Default reading.** A deploy is a code commit (feat, fix, perf, refactor) reaching the default branch, plus each `v*` tag; a project that deploys differently says so in its deployment plan. A failure is strict (reverted, or a fix naming a `DEF-nnnn` within 14 days) or loose (a fix within 14 days touching the same code files). Both are shown, because a history with few logged defects makes the loose number over-count. Cycle time needs ticket contracts (`aidlc-ticket-contract`) and `Task:` trailers; mutation needs Develop or Launch mutation runs. Until those exist, the report says "not measured yet" and does not guess.

## Workflow

1. **Run it**: `python3 .claude/skills/aidlc-delivery-metrics/scripts/delivery_metrics.py --weeks 12` (or `--format json`).
2. **Read the trend**, not one number: weekly deploys, then failure rate against frequency, then which module's mutation score fell, then the cycle-time tail.
3. **Name the bottleneck** with evidence: "p90 cycle time is 9 days; 6 of them are waiting for G3" or "the fix rate rose after unattended runs began". Each finding becomes an improvement-backlog item (`docs/aidlc/improvement-backlog.md`) with an owner, or a correction in `aidlc/active-memory/project.md`, through the owner.
4. In Curate, take it to the retrospective (`aidlc-retrospective`) and the framework audit (`aidlc-audit`).

## Rules

- Read-only: it reads git and the records and changes nothing.
- A metric is never a target for one change: never split commits or skip `fix:` to move a number.
