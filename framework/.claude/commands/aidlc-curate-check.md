---
description: AI-DLC Phase 5 Curate. Check the Curate exit criteria - post-incident reviews complete with their AI section, learned rules and fixtures pass, the instruction file and docs match the code, metrics reviewed. Read-only
argument-hint: "[--log <file>]"
disable-model-invocation: true
---

Check the Curate exit criteria. Read-only: report, don't fix.

`python3 .claude/skills/aidlc-delivery-metrics/scripts/curate_dashboard.py $ARGUMENTS --check`

| Criterion | Check |
|---|---|
| Every incident has a post-incident review; AI section where an agent was involved; root cause accepted by a person; learn actions | `pir_check.py` |
| Learned rules have fixtures that behave; no active rule fires on the branch | `rule_eval.py` (`--diff main` on a branch) |
| The instruction file cites only what exists; the review is on schedule | `instruction_check.py` |
| README, docs and runbook match the code | `doc_drift.py` |
| Metrics reviewed; backlog re-ranked | the owner, at the Curate review (`aidlc-retrospective`) |

Report one table (criterion, result, first finding, the command that fixes it). Escaped defects without a
class, rules without effect and debt are signals for the review, not failures. Never write a review row or a
status for the owner.
