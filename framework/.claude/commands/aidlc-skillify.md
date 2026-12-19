---
description: AI-DLC Phase 5 Curate. Turn a task done by hand three times into a skill with an eval, learned from the incidents or tickets that repeated it
argument-hint: "<what keeps being done by hand> [<PM-nnnn or tickets>]"
disable-model-invocation: true
---

Make a skill for `$ARGUMENTS`, with `aidlc-learn-loop` section 4.

1. Find the repetitions (post-incident reviews, tickets, the git log) and show them; fewer than three is
   usually too early, say so.
2. Draft `.claude/skills/aidlc-<name>/SKILL.md` (front matter `name`, `description` with the phrases a user would
   say) with a `Learned from: <PM-nnnn or tickets>` line, using `anthropic-skills:skill-creator` if it helps.
   Scripts are standard-library Python, read-only unless writing is the point.
3. Add `evals/` with two or three realistic prompts and, for each, what a good answer must contain and must
   not do. Run them once and show the results.
4. Run `aidlc_doctor.py` and `learn_metrics.py` (it checks learned skills have evals). The owner reviews the
   skill like code before it is committed.
