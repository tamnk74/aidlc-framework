---
description: Advance an AI-DLC feature by one step. Runs the next skill as its owning role, then stops
argument-hint: "<NNN> [go]"
disable-model-invocation: true
---

Move feature `$ARGUMENTS` one step forward in the AI-DLC cycle. Type it again after each step to run a
whole cycle: Analyze → G1 → Ideate → G2 → Develop (G3 per change) → Launch → G4, G5 → Curate → next intent.

1. Read `.claude/skills/aidlc-workflow-status/references/framework.md` if you haven't read it this session.
2. Run `aidlc_status.py --root aidlc/specs/<folder>` and take its first incomplete step. If no feature was
   given and several are active, list them and ask which one.
3. Say in two lines: where the feature is, the step, the skill, and the role that owns it.
   - If the step is a **gate**, don't run a skill: tell the user to type `/aidlc-gate <G> <NNN>`.
   - If the step is **deploying to production**, stop: a person runs it (R9).
4. Unless the arguments contain `go`, wait for the user to agree. Then adopt the persona
   (`.claude/agents/aidlc-<role>-agent.md` and `aidlc/knowledge/roles/<role>.md`) and run the skill.
5. Stop at the end of that one step. Report what was written, the questions still open with their owner,
   and the next command. Don't chain into the next step (`/aidlc-run <NNN>` does that), and never record a gate.
