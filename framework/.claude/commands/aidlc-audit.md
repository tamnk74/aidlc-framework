---
description: Audit the AI-DLC framework. Tokens, cost and time per skill run, what it produced, findings, and a framework review
argument-hint: "[collect|report|review] [NNN]"
disable-model-invocation: true
---

Audit the framework with the `aidlc-audit` skill, as Operations. Arguments: `$ARGUMENTS`.

1. Always start with `python3 .claude/skills/aidlc-audit/scripts/audit.py collect`, so the numbers are current.
2. **report** (the default): run `audit.py report` (add `--root <NNN>` when a feature was given). Present the
   spend, the costliest skills and runs, what the spend produced, and the findings, with your reading of
   which findings are real and why.
3. **review**: run `audit.py review`, then facilitate it as the skill describes: facts, previous actions,
   a decision per finding, the people's view, at most five owned actions. Stop for the people to agree;
   never mark an action agreed or the review validated on your own (R4).
4. Never write transcript text into the repository: counts and names only.
