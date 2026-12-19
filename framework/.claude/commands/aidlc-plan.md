---
description: AI-DLC Phase 3 Develop, step 3. The agent reads the repo and proposes a plan for one ticket; a person approves it before any code
argument-hint: "<NNN> <T-nnn>"
disable-model-invocation: true
---

Plan ticket `$ARGUMENTS`, as the Developer. Write no code in this command.

1. `ticket_check.py --root <NNN> --ticket <T-nnn> --entry` must pass; if not, stop and show why.
2. Run the `aidlc-task-plan` skill: read the ticket, spec, contract and the ADRs it cites; read the repo from the
   knowledge hub; write `construction/plans/T-nnn.md` (approach, files with tiers, interfaces, migrations, test
   surface per criterion, blast radius, rollback, agent and lane).
3. Run `plan_check.py --root <NNN> --ticket <T-nnn>` and fix every FAIL.
4. Show the plan and ask the person to approve or revise it. Record `Approved by: <name> on <date>` only on hearing
   it (R4). Then: `/aidlc-tests <NNN> <T-nnn>`. Never start coding in this command.
