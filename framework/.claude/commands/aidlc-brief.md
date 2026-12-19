---
description: AI-DLC Phase 1, Write the Requirements Brief. Problem, users, Given/When/Then criteria, constraints, decisions, open questions and risks in one document the Product Owner signs at G1
argument-hint: "<NNN>"
disable-model-invocation: true
---

Requirements brief for `$ARGUMENTS`, written by the Analyst for the Product Owner (`.claude/agents/aidlc-po-agent.md`).

1. Check that `inception/requirements.md` and `user-stories.md` exist. If not, stop and point to
   `/aidlc-analyze <NNN>`.
2. Run the `aidlc-requirements-brief` skill: the G1 gate pack first, then
   `inception/requirements-brief.md` from the inception files only, every line cited by ID.
3. Run `brief_check.py` and fix what it reports.
4. Give the path and a five-line summary. The Sign-off stays empty and the status `Draft` until the
   Product Owner approves at G1 (R4). Next: `/aidlc-gate G1 <NNN>`, then `/aidlc-ideate <NNN>`.
