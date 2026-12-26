---
description: AI-DLC Phase 2 Ideate, or the Spike lane. Answer one technical question with a time-boxed experiment, evidence kept, code thrown away
argument-hint: "<NNN> <question | SPK-n>"
disable-model-invocation: true
---

Run a spike for `$ARGUMENTS`, as the Architect (`.claude/agents/aidlc-architect-agent.md`), or as the Developer when the question is about code.

1. Resolve the feature. With no feature number, this is the Spike lane: create the folder with `aidlc_config.py new-feature` and
   write the question in `inception/intent.md`.
2. Run steps 1 and 2 of the `aidlc-spike` skill: is it a spike at all, then the question, what it blocks, the pass mark, both
   "if" lines, the method and the time box. Show the row and stop, unless the person already gave all of it.
3. Run the experiment outside the source tree, up to the time box. Keep the commands and their output. Never touch production or real
   personal data (R9).
4. Write the evidence and the answer, update everything the spike blocked, and run `spike_check.py --root <NNN>`.
5. Report the answer first, in one sentence, then how far to trust it and what it changed. Delete the code or leave it on a `spike/`
   branch. It is never merged.
