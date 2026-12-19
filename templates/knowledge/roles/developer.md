---
title: Developer guide
audience: [developer]
summary: Ticket, approved plan, tests first, build, review at the tier (G3).
owner: developer
reviewed: {{date}}
sources:
  - .claude/agents/aidlc-developer-agent.md
---

# Developer guide

`/aidlc-develop NNN [T-nnn]` runs one ticket: slice, plan (a person approves before code), tests first, build, review at the change's risk tier. You approve G3 only for a change you did not write (R6).

Your persona is `.claude/agents/aidlc-developer-agent.md`; the rulebook is
`.claude/skills/aidlc-workflow-status/references/framework.md`. Add this project's own pages (setup, conventions,
safety rules) to the knowledge hub and link them here.
