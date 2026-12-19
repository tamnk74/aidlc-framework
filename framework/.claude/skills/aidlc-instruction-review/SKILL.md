---
name: aidlc-instruction-review
description: Operations and Developer skill, AI-DLC Phase 5 (Curate). Keep the instruction file alive. Check that every path, script, flag, symbol, error code, env variable and command that .claude/CLAUDE.md and the rule files cite still exists. Check that the two copies of the safety contract agree. Find corrections old enough to re-check. Run the scheduled review in which a person removes stale rules and adds what incidents taught. Use whenever the user asks to review or clean up CLAUDE.md, the instructions, the rules or memory, asks whether they are still true, wants to add a lesson to the instructions, an agent followed an outdated rule, or the quarterly review is due, even if they only say "is CLAUDE.md still right?".
---

# AI-DLC instruction review

`.claude/CLAUDE.md` is the one document every agent reads every time, so its errors spread further than any other file's. A rule that names a renamed script sends the agent hunting. A correction that was true in December may be false by June. A safety rule copied in two places drifts, and an agent then follows whichever copy it read. This review keeps the file short, true and current.

## 1. Check what it cites

```bash
python3 .claude/skills/aidlc-instruction-review/scripts/instruction_check.py
```

It reads `.claude/CLAUDE.md`, `.claude/rules/*.md` and the AI-DLC memory files where they exist, and checks that each name exists:

- paths and globs, `pnpm` scripts and `--flags`;
- environment variables with the configured `env_prefix`, code symbols such as `authorizeOrder`, error codes such as `INVALID_INPUT`;
- `/commands` and scoped packages.

It also compares the `## Forbidden` and `## Mandated` bullets of `CLAUDE.md` and `project.md` when both exist.

- **FAIL**: a rule points at something that is gone, or the copies disagree. Fix the rule, not the code, unless the code is what went missing by mistake.
- **WARN**: the review is overdue, or a `(learned YYYY-MM-DD)` correction is older than `correction_review_days`.

The check is mechanical; it cannot tell whether a rule is still *wise*. That is the person's half.

## 2. The scheduled review (the person)

Every `instruction_review_days` days, and after a post-incident review with an `instruction` action, go through the file with the owner:

1. **Remove** what is no longer true or no longer needed:
   - corrections the code now enforces, such as a test or a learned rule `LR-n`;
   - rules about removed features;
   - duplicated text.
   A rule the code enforces belongs in the code; the file only needs a pointer.
2. **Add** what the incidents and the learn loop taught: one line under Corrections, `ALWAYS`/`NEVER` plus the reason and `(learned YYYY-MM-DD)`. Write it for an agent that has never seen the incident.
3. **Check the safety contract** (Forbidden, Mandated) against `README.md`'s first paragraph. A change to it is a Tier 3 change: threat model, line-by-line review.
4. **Keep it short.** If the file grew, move detail to `aidlc/knowledge/` or a skill, and leave a pointer.
5. **Record it** in `docs/aidlc/instruction-reviews.md`: date, reviewer, files, what was removed, what was added, result. Write the row only when the person did the review (R4).

## Rules

- Propose edits to the instruction file as a diff for the person to accept. Never rewrite it silently, and never drop a Forbidden rule without the person's explicit decision.
- The instruction file states rules. Never copy into it secrets, tokens, cluster names or personal details.
