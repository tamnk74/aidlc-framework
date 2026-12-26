---
description: AI-DLC Phase 2 Ideate. Validate the whole design against the Analyze brief - every checker, the end-to-end trace, and a fresh-context critic - before G2
argument-hint: "<NNN> [UOW-n]"
disable-model-invocation: true
---

Validate the Ideate output of `$ARGUMENTS` against the requirements from Analyze. Read-only: report, don't fix.

1. Run every checker whose artifact exists, and list the ones whose artifact is missing:
   - `decisions_check.py --root <feature>` (design note)
   - `breakdown_check.py --root <feature>` and `spike_check.py --root <feature>` (only when `construction/breakdown.md` and
     `construction/spikes.md` exist)
   - `diagram_check.py <feature>/construction/diagrams.md`
   - per unit: `openapi_check.py --stories` (and the project's contract check, if any) on `construction/<unit>/openapi.yaml`,
     `spec_check.py --root <feature> --unit <UOW-n>`
   - per prototype: `prototype_check.py design/prototypes/P-nn-<slug> --root <feature>`
   - `direction_check.py --root <feature>` and `critique_check.py --root <feature>` (UI only, when `design/visual-direction.md` and
     `design/critique.md` exist)
   - `design_trace.py` (UI only), `threat_check.py` (when there is a threat model), `tc_check.py`, `tasks_check.py`
   - `aidlc_trace.py --root <feature> --gaps-only`
2. Dispatch `aidlc-design-critic-agent` in validate mode with the feature folder and
   `Conversation language: <the language of this conversation>`: requirements not met, contradicted, invented, assumed.
3. Report one table: check, result, the first findings, the owner who fixes each (R2). Then the critic's findings.
4. If everything passes: G2 is ready, type `/aidlc-gate G2 <NNN> [UOW-n]`. Otherwise name the command that fixes
   the first blocker. Never record a gate.
