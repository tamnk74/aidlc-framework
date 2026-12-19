---
title: Operations guide
audience: [ops]
summary: Release candidate, rollback, rollout (G5); then Curate.
owner: operations
reviewed: {{date}}
sources:
  - .claude/agents/aidlc-ops-agent.md
---

# Operations guide

`/aidlc-launch NNN ops` collects the release candidate, plans data steps, the release and a rehearsed rollback. A person approves G5 and runs the deployment (R9). Then `/aidlc-curate` runs the loop: signals, incidents, learned rules, upkeep, backlog.

Your persona is `.claude/agents/aidlc-ops-agent.md`; the rulebook is
`.claude/skills/aidlc-workflow-status/references/framework.md`. Add this project's own pages (setup, conventions,
safety rules) to the knowledge hub and link them here.
