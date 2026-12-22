---
description: AI-DLC fast lane. One small, low-risk change (one story, Tier 1-2) on a single page - one approval before the code covers G1 and G2, then tests, code and pre-review run without a stop to G3
argument-hint: "<what you want | NNN>"
disable-model-invocation: true
---

Fast lane for: $ARGUMENTS, with the `aidlc-fast-lane` skill.

1. A number: go on where that page is (`change_check.py --root <NNN> --require-approved` says whether it is approved). Text: read the
   code it touches, create the folder with `--lane fast`, and write the page.
2. Check the page. It does not fit the lane: say which limit and why, offer `/aidlc-new`, and stop.
3. Show the page, assumptions first, and **stop for one approval**. Only on a named person's words add the G1 and G2 rows that
   `aidlc_gate.py G2 --root <NNN>` prints, both in one Edit (R4).
4. Then without stopping: branch, tests first with the red run recorded, code until green, baseline check, commits with their
   trailers, AI pre-review, review record.
5. Run the G3 pack, show it, and **stop for the reviewer** (R6). Never merge, push or record G3 yourself.
