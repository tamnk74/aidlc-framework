---
description: AI-DLC Phase 5 Curate, closing the loop. Turn a defect or post-incident finding into a learned review rule (LR-n) with bad/good eval fixtures, proposed until the owner accepts it; or measure whether the rules work
argument-hint: "<DEF-nnnn | PM-nnnn | metrics>"
disable-model-invocation: true
---

Run the learn loop for `$ARGUMENTS` with the `aidlc-learn-loop` skill.

- **metrics**: `learn_metrics.py`. Show recurrence per class before and after each rule, classes that keep
  coming back with no rule, and defects with no class. Stop there.
- **a defect or a review**:
  1. Make sure the defect has a `Defect class:`; ask the owner to agree the class word.
  2. Decide with the owner what would have caught it: a pattern rule, a review rule, a test, or an
     instruction line (`/aidlc-instructions`). A test is often the better answer; say so.
  3. For a rule: add the `LR-n` row to `aidlc-code-review/references/learned-rules.md` with status `proposed`,
     write `evals/LR-n/bad.*` and `good.*`, and run `rule_eval.py --rule LR-n` until the fixtures behave and
     it does not flag today's code.
  4. Show the rule, the fixtures and the eval. It becomes `active` only on the owner's words, with a change-log
     row naming them (R4). Link the `LR-n` in the post-incident review's action.
