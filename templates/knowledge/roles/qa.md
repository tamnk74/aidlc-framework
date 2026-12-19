---
title: QA guide
audience: [qa]
summary: Test plan and cases (G2); assurance and the release recommendation (G4).
owner: qa
reviewed: {{date}}
sources:
  - .claude/agents/aidlc-qa-agent.md
---

# QA guide

Before code you write the test plan and cases from the spec; at Launch `/aidlc-assure NNN` runs the full suite on the release candidate, and you execute the cases, log defects and recommend GO or NO-GO. You judge from the spec, never from the code (R5).

Your persona is `.claude/agents/aidlc-qa-agent.md`; the rulebook is
`.claude/skills/aidlc-workflow-status/references/framework.md`. Add this project's own pages (setup, conventions,
safety rules) to the knowledge hub and link them here.
