---
description: AI-DLC Phase 3 Develop. Review built UI code for accessibility, focus, forms, motion, long content and component structure - a script on the changed lines, then the running app by keyboard and at three widths
argument-hint: "[<NNN> <T-nnn>] | <file or folder ...>"
disable-model-invocation: true
---

UI review of `$ARGUMENTS`, as the Developer (`.claude/agents/aidlc-developer-agent.md`), with the `aidlc-ui-quality` skill.

1. A ticket, or nothing: `ui_check.py --base <default branch>`, the lines the change added. Files or folders: `ui_check.py <paths>`.
2. Read the changed screens against `ui-rules.md` (and `react-rules.md` when the project uses React).
3. Try them in the running app: keyboard, widths, zoom, states, reduced motion, target size. What could not be tried is
   `not measured`, never a pass.
4. Report as the skill says. For a ticket, put it in the `aidlc-code-review` report as `## UI`. Offer to fix; re-run after fixing.
