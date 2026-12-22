---
name: aidlc-tier-review
description: Developer skill, AI-DLC Phase 3 (Develop), the human half of Gate G3. Work out a change's risk tier from the paths it touches (docs/aidlc/risk-tiers.md), clear the mechanical comments with the AI pre-review, then guide a person who did not write the change through the reviewer checklist for that tier and record what they verified, and check the record with a script. Use whenever the user asks what tier is this, how carefully must this be reviewed, review checklist, line-by-line review, record my review, prepare the PR for review, or is this ready for G3, even if they only say "can you set up the review?".
---

# AI-DLC review at the tier

Not every change deserves the same review. A copy fix needs a glance; a change to the write guard needs a person reading every line. The tier of the change, from the paths it touches, decides the standard, and the checklist makes that standard concrete enough to tick. The AI clears the mechanical comments first so the person spends their attention on what only a person can judge.

## Workflow

1. **Find the tier**:
   ```bash
   python3 .claude/skills/aidlc-tier-review/scripts/tier_check.py --base main
   ```
   It lists each changed file with its tier and why, and the standard the review needs. If it is higher than the ticket says, update the ticket.
2. **AI pre-review**: run `aidlc-code-review` (diff guard, the `aidlc-reviewer-agent` in a fresh context). Fix or answer every finding before asking a person. Record where the report is.
3. **Tier 3 extra**: run the mutation gate on the critical modules the change touches (`aidlc-mutation-gate`), and check the threat model rows it mitigates have a test.
4. **Prepare the record** at `construction/reviews/T-nnn.md` from `references/review-record-template.md`, with the checklist items for every tier up to the change's tier from `references/reviewer-checklist.md`, unticked. Fill the PR description from `.github/pull_request_template.md`: ticket, plan, model and command, tier.
5. **Hand it to a person who did not write it** (R6). They read, tick, list the Tier 3 files they read line by line, and say what they verified by hand. Tick only what they tell you they checked; write `Reviewed by: <name> on <date>` only on hearing it (R4). An item that does not apply is ticked with `(n/a: <why>)`.
6. **Check the record**:
   ```bash
   python3 .claude/skills/aidlc-tier-review/scripts/tier_check.py --root NNN --ticket T-003 --base main --review
   ```
   With `[review] source = "pull_request"`, the approval itself is the reviewer's on GitHub, and G3 reads it there:
   ```bash
   python3 .claude/skills/aidlc-tier-review/scripts/pr_review_check.py --pr 42 --base main
   ```
   It fails until someone with write access, who neither opened the pull request nor wrote a commit in it, approves the code as it is now. Tell the person who is still needed; never approve for them.
   Then prepare the gate pack: `/aidlc-gate G3 NNN T-003`.

## Rules

- The AI never ticks an item on its own reading, and never records a review it did not hear.
- Who wrote it decides who may review it. A commit an agent wrote (`Co-Authored-By: Claude ...`) is the agent's; the owner may review it. A commit the owner wrote by hand (`Model: none`, or code whose commit names no model) cannot pass G3 on the owner's own review: say so plainly and ask who else can review.
- With `source = "pull_request"` the rule is stricter: whoever opened the pull request or is an author of a commit in it cannot approve it, even when an agent typed the code. `record` is for one person working alone.
- A finding the reviewer marks blocking is fixed before G3, then re-reviewed at the same tier.
