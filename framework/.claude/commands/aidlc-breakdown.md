---
description: AI-DLC Phase 2 Ideate. Break a complex technical task into components and seams, spikes for the unknowns, an order that always works, and then tasks
argument-hint: "<NNN | the technical task> [split|spikes|sequence|tasks|check]"
disable-model-invocation: true
---

Break down `$ARGUMENTS`, as the Architect (`.claude/agents/aidlc-architect-agent.md`).

1. Resolve the feature. A technical task in plain words with no feature yet is intake: point to `/aidlc-new <the task>` and stop (R1).
   G1 must be approved; if not, point to `/aidlc-gate G1 <NNN>`. If G2 is already approved, a changed boundary goes through `/aidlc-cr` (R3).
2. Decide whether it needs a breakdown at all (`aidlc-technical-breakdown`, step 1). If not, say why in one sentence and
   point to `/aidlc-ideate <NNN> plan`. Do not write a document nobody needs.
3. Take the part named in the arguments, or else the first unfinished one. One part per turn, then stop:
   - **split**: `aidlc-technical-breakdown`. Components, who owns which data, the seams, the cuts not made. The person confirms the cuts.
   - **spikes**: `aidlc-spike` for every `SPK-n` in the Unknowns column, the one that could change the plan most first. The
     person sees the questions before anything runs, and the answers after.
   - **sequence**: `aidlc-build-sequence`. Steps that each merge, leave the system working and can be undone.
   - **tasks**: `aidlc-task-breakdown`, one step at a time, with `STEP-n` and `CMP-n` in Refs. It needs the contracts and specs of the
     units it plans; if they are missing, name the command that writes them (`/aidlc-contract`, `/aidlc-spec`).
   - **check**: `breakdown_check.py --root <NNN>`, `spike_check.py --root <NNN>` when there are spikes, `tasks_check.py --root <NNN>`
     when there are tasks. Report only.
4. Show the result as a table with the diagram from the document, name the cut or the step you are least sure of and the open questions, and
   say which part comes next.
