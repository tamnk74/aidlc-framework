# Instruction file reviews

The instruction file (`.claude/CLAUDE.md`) is read by every agent in every session. A stale rule misleads all of
them, so it is reviewed on a schedule (`[curate] instruction_review_days` in `aidlc/config.toml`, 90 by default) and
after any incident whose post-incident review adds an `instruction` action. `/aidlc-instructions` runs the review;
`instruction_check.py` reads the last date below.

A row is written only when the named person did the review (R4).

| Date | Reviewer | Files | Removed | Added or changed | Result |
|---|---|---|---|---|---|
