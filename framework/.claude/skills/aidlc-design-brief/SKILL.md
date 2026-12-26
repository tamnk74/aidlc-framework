---
name: aidlc-design-brief
description: Designer skill, AI-DLC Phase 2 (Ideate), first step of the design track. Turn validated requirements and user stories into a design brief covering purpose and success, scope of this design pass, personas, key journeys, design constraints derived from NFRs (accessibility, devices, performance), platform and fidelity, content and tone, assumptions and open questions. Asks a short round of design questions first. Use whenever the user wants to start UI or UX design, a design brief, design kickoff, creative brief, "what should the design cover", or moves from requirements to screens, even if they only say "let's design this".
---

# AI-DLC design brief

The brief is the designer's contract with the requirements. It decides what this design pass covers
and which constraints every screen must respect, before anyone draws. Without it, screen specs pick
scope by accident and NFRs such as accessibility show up as late rework.

## Inputs

`aidlc/specs/NNN-slug/inception/requirements.md`, `user-stories.md`, `units-of-work.md` and `glossary.md`.
If requirements are not `Validated` (Gate G1 not passed), say so: a brief on draft requirements is
allowed but must be labelled as such. Also look for an existing design system (`design-hub/`) and
existing UI in the repo; staying consistent with what users already know is a constraint, not a
preference.

## Stage 1: Clarify (then stop)

From `references/design-questions.md`, ask only what the requirements don't already answer:
platforms and breakpoints, design system, fidelity and purpose, scope (which units first), content,
accessibility target, data realism, risky flows, the primary action per key screen. Number the
questions, offer options with a `(suggested)` default, and offer "use defaults". Wait for answers.

In a run (`/aidlc-run`), these questions belong to the `decisions` round (framework section 3, Runs).

## Stage 2: Write the brief

Write `aidlc/specs/NNN-slug/design/design-brief.md` from `references/brief-template.md`, starting with
`Status: Draft`. Rules:

- **Scope by unit and story.** List the units and stories this pass covers. Stories with no UI are
  listed as "no UI" with the reason, so the screen inventory can account for them.
- **Every NFR that affects design becomes a design implication** (WCAG level → contrast, focus,
  target size; performance → skeleton states, pagination; localisation → text expansion).
- **Journeys name their stories.** Each key journey lists the story IDs it walks through; these
  become the user flows in aidlc-screen-specs.
- **Design system.** Name the source (`design-hub/`). If none exists, the next step is
  `aidlc-visual-direction`, and the brief says so; don't pick colours or fonts here.
- Defaults you chose go under Assumptions with the question they answer (R10).

## Stage 3: Validate

Present the brief in a short summary (scope, journeys, constraints, open questions) and ask the
design lead to confirm. Only they move it to `Status: Validated on <date>`. Next step:
`aidlc-visual-direction` if there is no design system (`design-hub-tokens` when the team has one that is not in the repo yet), otherwise aidlc-screen-specs.

## Boundaries

- Don't change requirements. A missing or contradictory acceptance criterion goes to the Product
  Owner as an open question (R2).
- Don't design screens or pick components here; that is the next skill's job.
