---
description: AI-DLC Phase 5 Curate. Find and rank technical debt from evidence - coverage, missing tests, hotspots, untraced TODOs, lint suppressions, skipped tests, mutation survivors, stale flags and ADRs - weighted by risk tier, for the owner to pick into the backlog
argument-hint: "[--days 90] [--top 25]"
disable-model-invocation: true
---

Technical debt review (`$ARGUMENTS`) with the `aidlc-tech-debt` skill.

1. The project's coverage command (`[commands] coverage` in `aidlc/config.toml`; skip it when there is none), then
   `python3 .claude/skills/aidlc-tech-debt/scripts/debt_scan.py --out aidlc/curate/debt.md`.
2. Walk the top items with the owner: what done looks like (a number), and the lane (`/aidlc-refactor`, a small
   change with the test first, or an ADR).
3. The owner picks; add only their picks to `docs/aidlc/improvement-backlog.md` with the `DEBT-n` evidence, and
   re-rank with them. The top item becomes `/aidlc-new <item>`.
