---
description: AI-DLC Phase 2 Ideate, design track, for a project with no design system. Two or three visual directions from the product's own subject, shown on a real screen with contrast checked, then a person chooses and it becomes the design tokens
argument-hint: "<NNN> [what you already know about the look] | <NNN> choose VD-<X> <why>"
disable-model-invocation: true
---

Visual direction for `$ARGUMENTS`, as the Designer (`.claude/agents/aidlc-designer-agent.md`).

1. Resolve the feature; it must have a UI and a design brief. If the project already has a design system
   (`design-hub/tokens.json`, `[design] tokens`), stop and say so: a new look is then a decision with an ADR. With `choose`, go to step 4.
2. Run the `aidlc-visual-direction` skill, steps 1 to 4: subject and material, two or three directions, a specimen of the
   main screen for each, `direction_check.py`. Fix every FAIL. Publish the side-by-side index when the session can.
3. Show per direction where it comes from and what it gives up, recommend one, and stop.
4. Record the choice in the person's words (R4), then make it the system: `design-hub-tokens`, `rules.md`,
   `[design] tokens`. Next: `aidlc-screen-specs`.
