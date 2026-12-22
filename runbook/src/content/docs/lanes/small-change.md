---
title: Small change (fast lane)
description: One small, low-risk change on a single page, with one approval before the code and one after.
---

`/aidlc-fast <what you want>` takes one small change from intent to review. One page, `change.md`, holds the story, the criteria, the
files and the plan.

## When it fits

- One story, at most five criteria, 10 files and 200 changed lines of code.
- Every file is Tier 1 or 2 in `docs/aidlc/risk-tiers.md`.
- No new component or dependency, no contract others rely on, no migration, no new access to personal, payment or secret data.
- `git revert` undoes it completely.

Anything else is a feature: `/aidlc-new`. The two size limits are `fast_max_files` and `fast_max_code_lines` under `[develop]`.

## What happens

1. Claude reads the code, writes the page and checks it. What you left open is listed under Assumptions.
2. **You approve the page.** That one yes covers G1 and G2. Claude adds both rows and the guard shows them to you.
3. Claude writes the failing tests, then the code, then runs the checks and its own review, without stopping.
4. **Someone reviews the code: G3.** `/aidlc-gate G3 003 T-001`. Then you ask for the merge.

`/aidlc-fast 003` goes on with a page you started earlier.

## What keeps it safe

The checks on the code are the same as for any ticket: tests first, the size cap, the review at its tier, the secret scan. G3 also fails when:

- the page changed after you approved it: the approval carries the page's fingerprint, so ask again;
- the diff touches a file that is not on the page, or any Tier 3 file;
- code was committed on an earlier day than the approval.

## When it outgrows the lane

Claude stops and says which limit broke. The page moves to `inception/change.md`, where the feature lane reads it as a source, and you type
`/aidlc-run 003`. G1 and G2 are asked for again.
