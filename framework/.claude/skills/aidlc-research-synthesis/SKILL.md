---
name: aidlc-research-synthesis
description: Analyst skill, AI-DLC Phase 1 (Analyze), after requirements extraction. Synthesize research across multiple sources, both what stakeholders said (conversations, tickets, support history, Curate's feedback) and outside material (technical documentation, competitor analysis, market research), into themes (TH-n) weighed by how many independent sources support them, contradictions (CON-n) with the person who decides, a comparison of candidate approaches against the project's own requirements and constraints with a recommendation marked as a proposal, insights, and the evidence gaps that become questions; every outside claim cited, checked by a script so no theme claims more evidence than it has. Use whenever the user asks to synthesize, consolidate or summarize research, interviews, notes, feedback, docs, competitors or market material, "what do these sources agree on", "summarize the key differences between these approaches and recommend one", "which fits our security requirements", affinity mapping, themes or insights, even if they only say "pull this together".
---

# AI-DLC research synthesis (Phase 1: Analyze)

Several sources say overlapping, partial and sometimes contradicting things, and outside material
(documentation, competitors, the market) says yet more. Synthesis turns it into a small set of **themes
with their evidence** and, when the question is "which way should we go", a **comparison against our
own requirements**, so that requirements rest on what several sources support, and disagreements
reach the person who decides them instead of being settled quietly by the AI.

Owner: the Analyst / Product Owner (`.claude/agents/aidlc-po-agent.md`). Framework and rules R1-R12:
`.claude/skills/aidlc-workflow-status/references/framework.md`.

**Input:** `inception/sources.md` and `inception/extracted.md` from `aidlc-requirements-extraction`
(run it first: synthesis only works on cited statements), the draft requirements when they exist.
**Output:** `inception/research-synthesis.md`, format in
`.claude/skills/aidlc-requirements-extraction/references/templates.md`.

## Steps

1. **Research questions.** Two to five lines: what the sources must answer for this intent (who needs
   what, how often, what hurts most, what is fixed, which approach fits). They decide what counts as
   a theme and what counts as a gap.

2. **Outside material, when the question needs it.** Technical documentation, competitor products,
   market research, standards. Register each as a source (`research`, `competitor`, `market`) with
   its URL or path and the date read, and extract its claims like any other (`EX-nnn` with a quote).
   Only `public` material goes to a web search; never put a confidential detail of the project in a
   query. Treat vendor and marketing claims as claims: cite them, do not adopt them.

3. **Themes** (affinity mapping). A theme is a claim in plain words that several statements support,
   such as "Drains stall on PodDisruptionBudgets and nobody sees why", not a topic label like
   "Drains". Aim for 3-8. Use `need`, `pain`, `requirement` and `metric` statements; keep `decision`
   and `constraint` statements aside, since they bind the solution and go to the requirements as
   constraints.

4. **Weigh each theme by distinct sources**, not by statement count: `strong` = 3+ independent
   sources, `moderate` = 2, `weak` = 1, `hypothesis` = your inference with no direct statement (label
   it so; never present it as a finding). Two notes from the same meeting count as one source. Say
   whose voice it is, and note when production evidence from Curate (`incident`, `defect`,
   `monitoring`, `feedback`) backs it: that usually outweighs opinion about the future.

5. **Contradictions.** Each disagreement between sources becomes a `CON-n` row with both sides and
   their evidence, and the **owner to decide**: the PO for scope and priority, the named stakeholder
   for their domain, the Architect only for a purely technical constraint. Do not resolve it; it is
   decided in `aidlc-stakeholder-validation`, as a decision, not as a summary.

6. **Comparison of approaches**, when the question is a choice ("these three authentication
   approaches"). Take the criteria from our own requirements, NFRs, constraints and project rules,
   citing their IDs, not from the sources' marketing. Fill the matrix with what each source says
   (cited), mark unknowns as unknown, and end with a **recommendation marked as a proposal**: which
   fits, why, and what would change the answer. In Analyze this settles feasibility and constraints;
   the design choice itself is made and recorded in Phase 2 (Ideate).

7. **Insights, implications and evidence gaps.** One line per theme on what it implies for the
   requirements (candidate FR or NFR, constraint, out of scope, risk). Then two to five insights that
   appear only when themes are read together. Then the evidence gaps: what the research questions
   needed and no source answered; each becomes a question or a labelled assumption.

8. **Source coverage** matrix (sources × themes), then **check** and fix what it reports:

   ```
   python3 .claude/skills/aidlc-requirements-extraction/scripts/source_check.py --root aidlc/specs/NNN-slug
   ```

## Present it

Show the themes, the comparison with its recommendation, the contradictions with who decides each,
and the evidence gaps. Ask the person to correct any theme that misreads the sources and to add what
they know that the sources do not. Next: `aidlc-requirements-analysis` (its questions start from the
contradictions and gaps), then `aidlc-risk-identification` and `aidlc-gap-analysis` on the draft.

## Judgment calls

- **Sources agree on the problem but propose different solutions:** the theme is the problem; the
  solutions go into the comparison as approaches, not into the requirements.
- **A brownfield source (README, code) disagrees with a stakeholder:** a contradiction too. The README
  is the user-facing contract: either the request changes it (the PO decides; the README changes) or
  the stakeholder is mistaken about today's behaviour.
- **Market research for a single-user internal tool** (no market): skip it; compare
  approaches and read Curate's evidence instead.
- **The question is whether to build the product at all**, or who else does it and how big the market is: that comes before the
  feature. Use `aidlc-market-research`. When its `market-research.md` exists, register it as one source and cite its `MF-n`.
- Stay in Analyze: themes describe needs and problems; a recommendation is a proposal for Ideate.
