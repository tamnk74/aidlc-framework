---
name: aidlc-gap-analysis
description: Analyst skill, AI-DLC Phase 1 (Analyze), on the draft requirements before stories and again before Gate G1. Identify what is missing from the requirements, which questions must be answered before design can begin, and which assumptions still need validation, by linting the requirements with a script (vague words, missing numbers, FRs without a source, IDs defined nowhere, TBDs, ambiguity against the guide's 10% target) and walking fixed lenses (outcome, actors and permissions, data lifecycle, states, errors and recovery, limits, non-functional categories, integrations, security and privacy, existing behaviour, the project's safety rules, operations, testability, out of scope). Every gap (GAP-nn) is routed to a question with an owner, a proposed requirement, an assumption to validate, a risk or out of scope. Use whenever the user asks what is missing, "list all questions we need to ask stakeholders before we can begin design", which assumptions need validation, edge cases, ambiguity, "is this spec complete", or wants the requirements checked before sign-off, even if they only say "poke holes in this".
---

# AI-DLC gap analysis (Phase 1: Analyze)

A requirement that is missing costs nothing to add now and a great deal to discover in Develop or in
production. Gap analysis looks for what is **not** written: the actor nobody mentioned, the error
nobody described, the number nobody gave, the assumption nobody checked, the rule of the product the
request would break. Its output is the list of questions that must be answered before design starts.

Owner: the Analyst / Product Owner (`.claude/agents/aidlc-po-agent.md`). Framework and rules R1-R12:
`.claude/skills/aidlc-workflow-status/references/framework.md`.

**Input:** `inception/intent.md`, `inception/requirements.md` (a draft is fine), and when present
`extracted.md`, `research-synthesis.md`, `user-stories.md`.
**Output:** `inception/gap-analysis.md`; new rows in the Open questions and Assumptions sections of
`requirements.md`. Formats in `references/gap-lenses.md`. Risks go to `aidlc-risk-identification`.

## Steps

1. **Lint first**, so the mechanical problems are out of the way:

   ```
   python3 .claude/skills/aidlc-gap-analysis/scripts/gap_check.py --root aidlc/specs/NNN-slug
   ```

   It reports vague words without a number, NFRs without a measurable target, FRs without a source
   (an FR no source supports is struck in human review), citations that do not resolve, IDs cited in
   `inception/` and defined nowhere, `TBD` cells, unvalidated assumptions and the ambiguity ratio.

2. **Walk the lenses** in `references/gap-lenses.md`, in order, asking each one's question of the
   requirements as written. A lens that finds nothing gets no row; a lens that does not apply is
   skipped. For the existing-behaviour and project-rules lenses, read the README and the code the
   intent touches (or ask `aidlc-knowledge-hub`): stakeholder conversations rarely surface those gaps.

3. **Route each gap** (`GAP-nn`) with a severity:

   | Severity | Meaning |
   |---|---|
   | `high` | Could change the shape of the solution, the scope, or break a project rule |
   | `medium` | Changes a requirement's behaviour or an acceptance criterion |
   | `low` | A detail that a sensible default can cover |

   | Route | Do this |
   |---|---|
   | `OQ-n` | A question only a person can answer: an Open questions row with an owner and what it blocks |
   | `FR-nnn` / `NFR-nnn` | The answer is already in the sources: propose the requirement, marked new, for the PO to confirm |
   | `A-n` | A safe default: an assumption with the risk if it is wrong and `Validated: no` until its owner confirms |
   | `RK-nn` | Something that could go wrong whatever is decided: hand it to `aidlc-risk-identification` |
   | `out of scope` | The PO already excluded it: write it under Out of scope so it stays excluded |
   | `none: <reason>` | On reflection not a gap |

   You may propose a requirement; you never decide one (R4). A `high` gap is never left `open`.

4. **The questions before design.** Collect every `OQ-n` that blocks design (its `Blocks` cell names
   an FR, a story or "design") and every assumption with `Validated: no`. Run `aidlc-question-sweep`
   on them: it adds what other roles and a fresh-context analyst would ask, removes what is already
   answered, ranks by impact and gives each an owner and a default. That ranked list is the answer to
   "what must we ask stakeholders before we can begin design".

5. **Ambiguity.** Report `open questions ÷ requirements`. Under 10% is the target at G1; above it,
   either answer questions or record which ones the PO accepts as open, and why.

6. **Re-run the lint** until it has no failures, and write the summary at the top of `gap-analysis.md`:
   ambiguity, gaps by severity and route, the questions that block design, the assumptions to validate.

## Present it

Lead with the high gaps and the questions that block design, each in one line with its owner. Ask the
person to answer, confirm or accept what they own; questions for other stakeholders go into
`aidlc-stakeholder-validation`. Do not move to stories while a `high` gap is open.

## Judgment calls

- **Small change lane:** the lint and the lenses marked "always", nothing more.
- **Every lens finds something:** the intent is too big for one pass; propose splitting it.
- **A gap is really a design question** ("which library", "which endpoint"): an Open question owned
  by the Architect for Phase 2; ask the person only what they must decide now.
- Stay in Analyze: a gap names missing behaviour or information, not a design.
