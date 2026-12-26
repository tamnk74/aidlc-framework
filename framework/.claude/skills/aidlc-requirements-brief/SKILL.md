---
name: aidlc-requirements-brief
description: Analyst skill, AI-DLC Phase 1 (Analyze), the last step and the hand-off to Ideate. Write the Requirements Brief, the one document the Product Owner signs off at Gate G1 and the spec that steers every downstream agent, assembling the problem statement, the users, the Given/When/Then acceptance criteria, scope, constraints (budget, deadlines, compliance, data classification), the decisions taken, the open questions and the risk list, all drawn from the validated inception files and cited by ID, then check it with a script and the G1 gate pack. Use whenever the user asks for the requirements brief, a requirements document, BRD or PRD of one feature, spec summary, project charter, a one-pager for stakeholders, "write the brief", "assemble the requirements into one document", or wants to prepare Requirements Signoff or move to Ideate, even if they only say "write it up". For the PRD of a product or of several features, use aidlc-product-requirements.
---

# AI-DLC requirements brief (Phase 1: Analyze)

The inception folder holds the analysis in pieces that suit the people building it. The Product Owner
signs off one document, and every downstream role and agent starts from it: the **Requirements
Brief**. It puts the problem, the users, the acceptance criteria, the constraints, the open questions
and the risks in one place. **It adds nothing new**: every line summarises an inception file and cites
the IDs it comes from, so it cannot drift from the detailed spec without the check noticing.

Owner: the Analyst writes it; the Product Owner (`.claude/agents/aidlc-po-agent.md`) signs it at G1.
Framework and rules R1-R12: `.claude/skills/aidlc-workflow-status/references/framework.md`.

**Input:** everything in `aidlc/specs/NNN-slug/inception/`, after stakeholder validation.
**Output:** `inception/requirements-brief.md` (`Status: Draft` until G1), format in
`references/brief-template.md`.

## Steps

1. **Run the checks first**, so the brief states facts rather than hopes:

   ```
   python3 .claude/skills/aidlc-workflow-status/scripts/aidlc_gate.py G1 --root aidlc/specs/NNN-slug
   ```

   The G1 pack runs the Phase 1 checkers (`gap_check.py`, `risk_check.py`, and `source_check.py`
   when there are sources). Fix what is yours to fix. What is left goes into the brief's Readiness
   section as it stands; never round a FAIL up.

2. **Write the brief** from `references/brief-template.md`, for a reader who was not in the
   conversation and for the agents of the next phases:
   - **Problem statement and users** from `intent.md` and the synthesis, with the success metric.
   - **Acceptance criteria**: every Must story with its Given/When/Then criteria written out (IDs kept:
     `US-004.2`); Should and Could stories by title and ID.
   - **Constraints**: budget, deadlines, compliance duties, the data classification of what the
     feature touches, the project rules it must respect (the Forbidden and Mandated rules of the
     project's CLAUDE.md it comes near), and technology constraints stated by stakeholders.
   - **Decisions** taken in validation (`DEC-n`, who and why), **open questions** with owners, and the
     **risk list** (top risks from `risk_check.py`, all blockers).
   - Plain words and the glossary's terms; hypotheses and assumptions labelled as such.

3. **Check the brief**, then fix what it reports:

   ```
   python3 .claude/skills/aidlc-requirements-brief/scripts/brief_check.py --root aidlc/specs/NNN-slug
   ```

   It fails when a required section is missing, a Must story's criterion is absent, an open question
   or a high risk is left out, an ID does not exist, or the Sign-off section records an approval that
   `gates.md` does not (R4).

## Present it

Give the person the path and five lines: the problem, the size (requirements, stories, criteria,
units), the top risk, the open questions they must accept or answer, and the readiness line. The
Sign-off section stays empty until the Product Owner approves at G1 in their own words; then the gate
row is written in `gates.md`, the brief's status becomes `Validated on <date>`, and the work moves to
Ideate (`/aidlc-ideate NNN`), where the design starts from this brief. Next: `/aidlc-gate G1 NNN`.

## Judgment calls

- **Small change lane:** a short brief: the problem in two lines, the story with its criteria, the
  constraints and risks that apply. Skip the sections that would be empty, and say so.
- **The person wants another shape** (slides, an email, a one-pager): keep the same facts and IDs,
  change only the layout, and write it next to the brief, never instead of it.
- **Not ready** (FAIL in the gate pack, a high gap open): write the brief when asked, with Readiness
  saying so at the top. A brief is not an approval.
