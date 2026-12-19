---
description: AI-DLC Phase 2 Ideate, design track. Throwaway clickable prototype with two or three variants side by side, design tokens only, WCAG 2.2 AA, then findings the Product Owner decides on
argument-hint: "<NNN> <the question to answer> | <NNN> P-nn findings <notes>"
disable-model-invocation: true
---

Prototype for `$ARGUMENTS`, as the Designer (`.claude/agents/aidlc-designer-agent.md`).

1. Resolve the feature; the feature must have a UI. With `P-nn findings`, go to step 4.
2. Run the `aidlc-prototype` skill: frame the question with the Product Owner (stop for their answer if it is not
   in the arguments), then build `design/prototypes/P-nn-<slug>/` with two or three variants, each showing the
   populated, empty, loading and error states, using only the project's design tokens and the existing view patterns.
3. Run `prototype_check.py` and fix every FAIL. Publish the side-by-side index when the session can. List the
   keyboard and screen-reader pass a person must run. Stop: the person runs the sessions.
4. With findings: record them as F-n, present them by variant, and ask the Product Owner which change the design
   and which variant goes forward. Record only what they said, then fold each accepted finding into the brief,
   a screen spec, a story (through the PO) or a decision. The prototype is never copied into the source tree.
