---
description: AI-DLC Phase 3 Develop, step 6. Find the change's risk tier, run the AI pre-review, and prepare the human review at that tier for G3
argument-hint: "<NNN> <T-nnn>"
disable-model-invocation: true
---

Review `$ARGUMENTS` at its tier, with the `aidlc-tier-review` skill.

1. `tier_check.py --root <NNN> --ticket <T-nnn> --base main`: the tier of each changed file and the standard.
2. AI pre-review: the `aidlc-code-review` skill (diff guard, `aidlc-reviewer-agent` in a fresh context; `aidlc-ui-quality` when a screen changes). Fix or
   answer each finding; re-run the checks.
3. Tier 3: `/aidlc-mutate <NNN> <T-nnn>` and check the threat rows the change mitigates have tests.
4. Write `construction/reviews/T-nnn.md` from the record template with the checklist up to the tier, unticked, and
   fill the PR description from `.github/pull_request_template.md` (ticket, plan, model, tier).
5. Hand it to a person who did not write the change (R6). Tick what they say they checked; record
   `Reviewed by:` only on hearing it (R4). Then `tier_check.py ... --review`; with `[review] source = "pull_request"` they also approve on
   GitHub (`pr_review_check.py --pr <n>`). Then `/aidlc-gate G3 <NNN> <T-nnn>`.
