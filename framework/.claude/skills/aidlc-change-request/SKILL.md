---
name: aidlc-change-request
description: Product Owner skill, any AI-DLC phase after Gate G2 Spec Freeze (rule R3). Handle a change to a frozen spec, meaning an acceptance criterion, an NFR, an API contract, a screen or the threat model, as a numbered change request (CR-nnn) with an impact list of the test cases, tasks, screens, operations, defects and files that cite the changed IDs, a decision by the Product Owner (plus the Architect for contracts), and a tracked path from approved to built to verified. Use whenever the user wants to change a requirement, acceptance criterion, contract or design after sign-off, says scope change, change request, CR, "can we still change this", "the spec is wrong", "what breaks if we change US-003", asks for impact analysis of a requirement, or a developer or tester finds the frozen spec does not match reality, even if they only say "let's just tweak this AC".
---

# AI-DLC change request

After Spec Freeze the spec is what code and tests are checked against. Changing it quietly breaks
that: tests keep passing against a criterion nobody agreed to, or a contract drifts under a client.
A change request makes the change cheap but visible: what changes, why, what it touches, who said yes.

Rules R1-R12: `.claude/skills/aidlc-workflow-status/references/framework.md`. You act as the Product
Owner's analyst (`aidlc-po-agent`). The PO decides; you prepare.

## Is it a change request?

| Situation | What to do |
|---|---|
| The feature has not passed G2 | No CR. The owning role edits the document (R2) |
| Wording fix that changes no behaviour, no test and no contract | Owner edits; note it in the document's change log |
| An acceptance criterion, NFR target, contract, screen or threat-model row changes | **Change request** |
| The build does not do what the frozen spec says | A defect (`aidlc-test-execution`), not a CR |
| A new capability, several stories | A new feature folder and G1, not a CR |
| A test looks wrong | Back to its owner: the AC to the PO, the case to QA. Never weaken it to go green (R8) |

## Workflow

1. **State the change in one sentence** and name the IDs it touches (`US-004.2`, `NFR-003`, `SCR-002`,
   an `operationId`). If the user cannot name them, find them: search the feature folder, then confirm.
2. **Show the impact before anyone decides.**
   ```bash
   python3 .claude/skills/aidlc-change-request/scripts/cr_tool.py impact --root aidlc/specs/NNN-slug --ids US-004.2 NFR-003
   ```
   It lists the test cases, tasks (with their status), screens, operations, defects, threats and files
   that cite each ID, the passed results that will stop counting, and the checks to run again.
   Add `--contract` when an API contract changes. Turn the list into a plain cost: tasks to redo,
   cases to rewrite and re-run, whether a released unit is affected (then it also needs G4 and G5 again).
3. **Offer options.** Usually: do it now, do it in the next cycle (a feedback item, `aidlc-ops-feedback-loop`),
   or don't. Give a recommendation and the reason. A change that touches a released unit, money, or
   a security control gets the cautious default.
4. **Log it as proposed.**
   ```bash
   python3 .claude/skills/aidlc-change-request/scripts/cr_tool.py new --root aidlc/specs/NNN-slug \
     "Cancel window becomes 30 minutes" --driver "Support data: most cancels arrive at 15-25 min" --ids US-002.1 US-002.3 NFR-002
   ```
   The row lands in `inception/change-requests.md` with the affected IDs, cases and tasks filled in.
5. **Stop for the decision.** The Product Owner approves or rejects; the Architect too when a contract
   changes. Record it only when that person says so in the conversation (R4):
   ```bash
   python3 .claude/skills/aidlc-change-request/scripts/cr_tool.py status --root aidlc/specs/NNN-slug CR-002 approved --by "Lan (PO)"
   ```
6. **Apply an approved change, owner by owner (R2).** Each role edits only its own artifact and cites
   the CR in its change log: the PO the story or NFR; the Designer the screen and HTML; the Architect
   the contract, ADR (a new one that supersedes, never a rewrite of an accepted one) and threat model;
   QA the test cases; the Developer the tasks (new `T-nnn` rows, never edits to tasks already done).
   Then run the checks the impact step listed. Code follows through the normal path: task, tests
   first, G3. Commits and the PR cite the CR (`002/CR-003`).
7. **Close it.** `status CR-002 built` when the code is merged; QA re-runs the affected cases and sets
   `verified`. Check what is still open any time:
   ```bash
   python3 .claude/skills/aidlc-change-request/scripts/cr_tool.py check --root aidlc/specs/NNN-slug
   ```
   It fails on a decided row with no named approver, and lists test cases that passed before the
   change and have not been run since.

## Guardrails

- A rejected CR stays in the log. The record of what was refused, and why, saves the next discussion.
- One CR, one decision. Two unrelated changes are two rows.
- The CR count after G2 is a lifecycle metric (`aidlc_metrics.py`): many CRs on one story mean the
  analysis was thin there. Say so in the retrospective, don't hide it by batching.
- If the change request reveals a wrong decision rather than a new wish, the Architect records a
  superseding ADR.
