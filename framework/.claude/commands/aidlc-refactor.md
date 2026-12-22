---
description: AI-DLC Phase 3 Develop. Refactor code for readability or performance without changing behaviour - green before, green after, no assertion touched
argument-hint: "<file, symbol or area> [goal: readability | performance | extract | composition ...]"
disable-model-invocation: true
---

Refactor `$ARGUMENTS`, as the Developer. Behaviour does not change; if it must, this is a ticket, not a refactor.

1. Read the code and its tests; name what is wrong with it now and the target shape, following an existing pattern
   in the repo (name the file). Map the tier of every file it touches (`tier_check.py` after a dry list); a Tier 3
   file needs a ticket and a plan instead (`/aidlc-tickets`).
2. Before touching code: run its tests and record the result. If coverage of the area is thin, add
   characterisation tests first (they pin today's behaviour) and commit them on their own.
3. Show a short plan (files, steps, what stays public) and wait for the person's yes.
4. Refactor in small steps, running the tests after each. Never edit an assertion, skip or delete a test (R8).
   For performance, measure before and after with the same command and show both numbers.
5. Run the baseline check (`[commands] baseline` in `aidlc/config.toml`); commit `refactor: <what is clearer or faster>` with a `Task:` trailer when it serves a ticket.
   Then `/aidlc-review`.
