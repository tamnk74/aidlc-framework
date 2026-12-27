---
description: Prepare an AI-DLC gate (G1-G5). Evidence pack, open questions, approvers; records a decision only when a named person gives it
argument-hint: "<G1|G2|G3|G4|G5|all> <NNN> [scope, e.g. UOW-1 or T-012]"
disable-model-invocation: true
---

Prepare gate `$ARGUMENTS`, following the Gates section of the `aidlc-workflow-status` skill.

1. Run the gate pack:
   `python3 .claude/skills/aidlc-workflow-status/scripts/aidlc_gate.py <G> --root aidlc/specs/<folder> [--scope "<scope>"]`
   For G3 name the ticket and its pull request in the scope (`T-003, PR #42`), or leave the scope out to check every finished task that no
   G3 row names yet; add `--base <ref>` when the change does not start from the default branch. For G4 and G5 add `--allow-open-tasks` only when one unit
   ships while others stay open. Also run `aidlc_doctor.py --scope specs`.
   `all` prints every gate still open up to G4 on one page. Each stays its own decision.
2. Present: what is being approved, every check with PASS, WARN, FAIL or MANUAL (hide nothing), open
   questions, conditions still open from earlier gates, and who must approve (from `aidlc/config.toml` `[people]`).
3. Stop and wait. Write a row in `aidlc/specs/<folder>/gates.md` and update `aidlc/specs/README.md` only when
   a named person says in this conversation that they approve, approve with conditions, or reject. Never
   fill in an approver's name yourself and never approve on your own (R4). A FAIL can be accepted only by
   the approver, by name, as a condition. Add the row with the Edit tool, in the main session, one gate at a time: the guard
   shows the person the row to confirm, and refuses any other way of writing it.
4. After the row is written, ask the owning role to set `Status: Validated on <date>` on the approved
   document, and give the next command (`/aidlc-next <NNN>`).
