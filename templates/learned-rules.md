# Learned review rules

The review agent's library of rules learned from defects and incidents (AI-DLC Phase 5 Curate, the learn loop).
`aidlc-code-review` and `aidlc-reviewer-agent` read it on every review; `rule_eval.py --diff <base>` runs the
patterns against the added lines of a diff. It starts empty: `/aidlc-learn <DEF|PM>` adds rows.

How a row works:

- **ID** `LR-n` never changes and is never reused. Retire a rule by setting its status to `retired`; do not delete the row.
- **Class** is the defect class the rule prevents. A defect records it as `Defect class: <class>`, so
  `learn_metrics.py` can count recurrence before and after the rule was added.
- **Source** is where the rule came from: `DEF-nnnn`, `PM-nnnn`, or `seed: <rule>` for a rule taken from the
  safety contract before any defect.
- **Status**: `proposed` when drafted; `active` only after the person accepts it (R4), with their name and date in
  the change log below. An active rule's hit in a diff fails the review; a proposed rule's hit only warns.
- **Enforced by**: `pattern` (this table's regex is enough), `review` (a person or the reviewer agent judges by
  reading) or `test` (a test proves it; name it in the rule).
- **Applies to** lists globs, with `!glob` to exclude. The pattern is a Python regex matched against each added line.
  A literal `|` inside a cell is written `\|`.
- Every rule enforced by pattern has `evals/LR-n/bad.*` (each non-comment line must match) and `evals/LR-n/good.*`
  (no line may match). `rule_eval.py` checks both.

| ID | Rule | Class | Source | Added | Status | Enforced by | Applies to | Pattern |
|---|---|---|---|---|---|---|---|---|

## Change log

| Date | Rule | Change | By |
|---|---|---|---|
