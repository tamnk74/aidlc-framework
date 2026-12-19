---
description: AI-DLC Phase 5 Curate. Find where README, docs and the runbook no longer match the code - options, flags, scripts, routes, env variables, user-visible changes without a README change - and update them for the owner to check
argument-hint: "[--base main]"
disable-model-invocation: true
---

Living docs (`$ARGUMENTS`) with the `aidlc-living-docs` skill.

1. `python3 .claude/skills/aidlc-living-docs/scripts/doc_drift.py [--base <ref>]` and
   `python3 .claude/skills/aidlc-knowledge-hub/scripts/kb_build.py check`.
2. For each finding, read the code that is the truth (USAGE in `src/server/main.ts`, the route, the guard) and
   update the doc in its own style. Also the runbook entry for any incident since the last review.
3. Show the diff with the code reference for each change; the owner checks it. The README's first paragraph
   (the safety contract) is Tier 3: stop for their decision.
4. Re-run the checks until they pass.
