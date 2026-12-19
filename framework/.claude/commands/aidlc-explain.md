---
description: AI-DLC any phase. Explain unfamiliar code or a complex algorithm - what it does, why, the call path, the safety rules it enforces. Read-only
argument-hint: "<file, symbol, route or question>"
disable-model-invocation: true
---

Explain `$ARGUMENTS`. Read-only: change nothing.

1. Locate it: the knowledge hub first (`aidlc/knowledge/generated/` for routes, errors, flags, views), then the code.
2. Explain in this order, short: what it is for (the user-visible behaviour, README section), how it works (the
   steps, with file:line), who calls it and what it calls (the call path from the route or view), the data it
   reads or writes, and the safety rules it enforces or depends on (the project's write guards, environment checks,
   read-only mode, secret masking). For an algorithm, add a small worked example and its complexity.
3. Name the decisions behind it (ADR, D-n, spec) when there are any, and the tests that pin its behaviour.
4. End with what is surprising or risky about it, if anything. Do not propose changes unless asked.
