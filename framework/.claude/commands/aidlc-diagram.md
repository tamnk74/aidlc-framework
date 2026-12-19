---
description: AI-DLC Phase 2 Ideate. Mermaid diagram (context, container, sequence, dataflow, state, er) drawn from the real code and the design note, checked by a script
argument-hint: "<NNN|system> <context|container|sequence|dataflow|state|er> [subject]"
disable-model-invocation: true
---

Draw a diagram for `$ARGUMENTS`, as the Architect (`.claude/agents/aidlc-architect-agent.md`).

1. Run the `aidlc-diagrams` skill: read the code and the knowledge hub pages the diagram passes through, and the
   feature's design note and contracts. If the subject is unclear, ask which request, action or decision.
2. Draw only what was asked. Mark what the feature adds `(new)` or `(changed)` with a `%% D-n` / `%% US-nnn` trace.
   A write shows its guard and the typed `confirm`.
3. Write it to `construction/diagrams.md` (for `system`: the knowledge hub page that owns the topic) and run
   `diagram_check.py` on it. Fix every FAIL.
4. Show the diagram rendered with its caption, and the elements marked new.
