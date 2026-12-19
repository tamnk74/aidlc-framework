---
title: Change request
description: Change a spec after G2 without losing track of what it touches.
---

**When:** after G2, a criterion, NFR, contract or screen must change.

1. `/aidlc-cr 003 <what changes and why>`. Claude finds the IDs that change and runs `cr_tool.py impact`:
   every artifact, test case and task they touch.
2. It shows the impact and stops. The Product Owner decides, with the Architect when a contract changes.
3. Each owning role edits its own artifact (R2). Nobody edits someone else's.
4. `cr_tool.py check` and the downstream checks run again; `/aidlc 003` flags anything still stale.
5. Develop picks up the changed tasks; QA verifies.
