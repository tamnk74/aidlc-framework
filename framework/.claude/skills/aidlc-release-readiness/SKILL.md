---
name: aidlc-release-readiness
description: QA skill, AI-DLC Phase 4 (Launch), the QA exit gate. Evaluate the test plan's exit criteria against results, defects, acceptance-criterion proof, task status and the design review with a gate script, then write the release readiness report with a GO, GO with accepted risks, or NO-GO recommendation, known issues and named risk owners, and prepare Gate G4 for the Product Owner and QA lead. Use whenever the user asks are we ready to release, release readiness, go/no-go, QA sign-off, exit criteria check, test summary report, quality gate, or release notes on known issues, even if they only say "can we ship?".
---

# AI-DLC release readiness

The QA exit gate answers one question with evidence: does the build meet the exit criteria the team
agreed before testing started? QA recommends; the Product Owner and QA lead decide at G4. The report
is honest about what was not tested, because a confident report with holes costs more than a NO-GO.

## Workflow

1. **Collect the evidence.** Use the exit thresholds from `aidlc/specs/NNN-slug/qa/test-plan.md` as flags:
   ```bash
   python3 .claude/skills/aidlc-release-readiness/scripts/release_gate.py --root aidlc/specs/NNN-slug \
     --min-pass-must 100 --min-pass-all 95 --max-open-critical 0 --max-open-major 0
   ```
   It checks Must and overall pass rates (latest result per case), Must cases not run, every Must AC
   proven by a passing case, open Critical and Major defects, open tasks, the design review, and
   freshness (stories or cases changed after the last run). It prints a **proposed** recommendation.
   Also run the `results_tool.py summary` from aidlc-test-execution for the run overview.
2. **Read beyond the script.** Are the passing cases the right ones (look at the independent QA
   check)? Were NFR checks actually run with the plan's thresholds? Is anything not tested and why?
3. **Write** `aidlc/specs/NNN-slug/qa/release-readiness.md` from `references/release-readiness-template.md`.
   It must contain a line `Recommendation: GO`, `Recommendation: GO with accepted risks` or
   `Recommendation: NO-GO`; `aidlc_status.py` and `predeploy_check.py` read that line. Include the
   evidence table, coverage by story, open defects as known issues, not-tested areas, and each risk
   with a named owner who accepts it.
4. **A NO-GO lists what would change it**: the defects to fix, the cases to run, with owners.
5. **Prepare Gate G4**: present the report and ask the Product Owner and QA lead to decide. Record
   their decision in `aidlc/specs/NNN-slug/gates.md` only when they state it (R4). An accepted risk needs the
   name of who accepted it.

Next on GO: Operations finishes aidlc-observability-slo, runbooks (aidlc-incident-response) and
aidlc-deployment-plan for Gate G5.

## Rules

- Never soften the evidence to reach GO. Thresholds change only by updating the test plan, approved
  by the PO and QA lead, before the decision, and the report says so.
- Results older than the latest change to stories or cases are stale; re-run the affected cases.
