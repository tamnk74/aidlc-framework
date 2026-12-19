---
name: aidlc-ops-feedback-loop
description: Operations and Product Owner skill, AI-DLC Phase 5 (Curate). Close the AI-DLC loop by turning production feedback (SLO breaches, incidents and postmortems, support tickets, user feedback, analytics versus the success metric) into triaged, prioritized work that re-enters the right lifecycle phase as defects, new stories, NFR changes, technical-debt tasks, or a new intent for the next cycle. Use whenever the user asks what to do next after release, wants to prioritize feedback or a backlog, review production data against requirements, plan the next iteration, handle support tickets or user feedback, or start the next AI-DLC cycle, even if they only say "what's next after launch".
---

# AI-DLC operations feedback loop

AI-DLC is a loop: what operations learns becomes the next intent. Without a disciplined way to route feedback, production data piles up as an undifferentiated backlog. This skill classifies each item by what it really is, scores it consistently so prioritization is explainable, and routes it to the artifact and skill that should own it. Priority is a business call: the script ranks, the product owner decides.

## Inputs

Whatever production evidence exists: SLO and error-budget status (`aidlc/specs/NNN-slug/operations/observability.md` and the monitoring data the user provides), postmortems and their action items, open and deferred defects (`aidlc/specs/NNN-slug/qa/defects/`), support tickets, user feedback, usage analytics, and the intent's original success metric from `aidlc/specs/NNN-slug/inception/`. Ask for the data when it isn't in the conversation; never invent numbers.

## Workflow

1. **Review outcomes against intent.** Compare the success metric and SLOs with actuals: met, missed, unknown. State the gap plainly; this frames the next cycle.
2. **Collect feedback into a table** (`aidlc/specs/NNN-slug/operations/feedback/feedback.csv`) with columns `id,source,summary,type,reach,impact,confidence,effort`. Classify `type` using `references/routing.md`: `bug`, `enhancement`, `nfr`, `debt`, `question`. Merge duplicates and keep the original wording of the summary. Estimates are the user's or team's to confirm; propose them as defaults and mark them as such (reach 1-5, impact 1-5, confidence 0.1-1, effort 1-5).
3. **Rank and route:**
   ```bash
   python3 .claude/skills/aidlc-ops-feedback-loop/scripts/feedback_triage.py aidlc/specs/NNN-slug/operations/feedback/feedback.csv \
     --out aidlc/specs/NNN-slug/operations/feedback/triage.md --top 5
   ```
   It scores each item (reach x impact x confidence / effort), ranks them, and prints for each the artifact it belongs in: bugs to the defect log (aidlc-test-execution), enhancements to new stories (aidlc-requirements-analysis), NFR gaps to a requirements change plus possible ADR, debt to tasks (aidlc-task-breakdown), questions to clarification. It drafts story skeletons for the top enhancements.
4. **Check the ranking with judgment**: security or data-loss items outrank their score; items blocked by SLO budget policy go first; a vocal single customer is not reach. Flag where scores are weakly supported.
5. **Prepare the next cycle's intent** (a new feature folder `aidlc/specs/NNN-slug/` with the next free number; it re-enters Phase 1 Analyze and passes Gate G1 again): a short, plain-language statement (problem, who, desired outcome, success metric, constraints learned) ready to hand to aidlc-requirements-analysis, plus the list of tasks that can proceed directly (bugs, debt) without new analysis.
6. **Present for decision**: the ranked list, recommended scope for the next cycle, trade-offs, and what you recommend deferring. The product owner chooses.

## Principles

- Route by nature, not by who complained. A "feature request" that is really a reliability gap is an NFR problem.
- Keep traceability: new stories, tasks and defects reference the feedback ID (`FB-012`) so the loop is auditable.
- Say what the data can't tell you; a missing metric is itself a finding for the observability plan.
- This loop is about the product. How the team and the framework worked is aidlc-retrospective; run it first, while the cycle is fresh.
- An item that changes a frozen criterion or contract of a released feature goes through aidlc-change-request, not a quiet edit.
