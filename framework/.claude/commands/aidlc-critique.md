---
description: AI-DLC Phase 2 Ideate, design track (and Launch, on the running build). A fresh-context critic walks the key journeys on the rendered screens and ranks what gets in a person's way as DC-n; the Designer decides on each
argument-hint: "<NNN> [SCR-nnn ...] | <NNN> build <url>"
disable-model-invocation: true
---

Design critique for `$ARGUMENTS`, as the Designer (`.claude/agents/aidlc-designer-agent.md`).

1. Resolve the feature. It needs `design/html/`; with `build <url>`, use the running product and write
   `qa/design-critique.md`. Named screens limit the critique to them: `critique_check.py` will then list the others as not seen.
2. Run the `aidlc-design-critique` skill: render the screens, dispatch `aidlc-design-critic-agent` in screens mode with
   `Conversation language: <the language of this conversation>`, open the evidence of each finding, and write the record.
3. Present the findings, most serious first, with a recommendation for each, and stop for the Designer's decisions.
4. Fix what they said to fix, at its source; render and look again; then run `critique_check.py`. Never record a gate.
