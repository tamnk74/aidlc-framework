---
name: aidlc-design-decisions
description: Architect skill, AI-DLC Phase 2 (Ideate), first step of the architecture track. Read the signed-off brief from Analyze and list every decision it leaves open (D-n: data store, sync or async, build or buy, contract shape, where state lives), then for each one generate two or three viable options with trade-offs, failure modes and the reason to reject each, have a fresh-context critic argue against the favourite, record the person's choice and link the ADR, all in one design note checked by a script. Use whenever the user asks what needs deciding, design options, alternatives, trade-offs, pros and cons, "compare X vs Y", "which approach should we take", a design note, or starts the architecture of a feature after G1, even if they only say "how should we build this?".
---

# AI-DLC design decisions (Phase 2: Ideate)

A design is a handful of decisions. Most bad designs come from a decision nobody noticed was being
made, or from the first idea being accepted because it was the first. This skill makes each decision
visible (D-n), puts real alternatives next to it, has someone argue against the favourite, and leaves
the choice to a person. A short honest record of why is worth more than a long diagram.

Owner: the Architect (`.claude/agents/aidlc-architect-agent.md`). Rules R1-R12:
`.claude/skills/aidlc-workflow-status/references/framework.md`. Output:
`aidlc/specs/NNN-slug/construction/design-note.md`, format in `references/design-note-template.md`.

```
G1 brief -> 1. List decisions -> 2. Options -> 3. Challenge -> 4. Person chooses -> 5. ADR -> 6. Check
```

Stop after steps 1, 3 and 4 and wait for the person. Never move a decision to `chosen` yourself (R4).

In a run (`/aidlc-run`), do steps 1 to 3 without stopping, then ask for every choice at once in the `decisions` round (framework section 3, Runs).

## Step 1: List the decisions

Read the signed-off brief `inception/requirements-brief.md` (problem, users, criteria, constraints and
data classification, open questions, risks; G1 must be approved), then the detailed sources it cites,
`inception/requirements.md`, `user-stories.md`, `units-of-work.md`; and the
earlier ADRs in `aidlc/specs/system/adr/`, `aidlc/knowledge/roles/architect.md` and the pages it
points to, and the project's `CLAUDE.md` (Forbidden, Mandated). Then list every decision the brief leaves
open. Typical ones:

- where the data comes from (an external API, a database, a local state file) and how fresh it must be
- request-response vs server-sent events vs WebSocket; polling interval
- new route vs extending an existing one; new view vs a tab in an existing view
- what is cached, where, for how long, and how it is invalidated
- whether it writes anything, and which guard governs it (the project's write and delete guards)
- a new dependency vs code we own; build vs buy

One row per decision in the `## Decisions` table. `Drives` names the FR, NFR or US IDs that force the
decision; a decision no requirement forces is probably not needed. Mark `Tier 3: yes` when any option
touches a path in `docs/aidlc/risk-tiers.md` or a Forbidden/Mandated rule: such a feature needs
`aidlc-threat-model` before G2. Mark `ADR needed: yes` when someone could reasonably reverse the
choice later. Don't list a decision that an accepted ADR or the code style already settles; cite it
under `## Already decided` instead.

Present the list and stop: the person may add, merge or drop decisions.

## Step 2: Options

For each open decision write `## D-n: <decision>` with an options table: two or three **viable**
options (a straw man does not count), each with approach, pros, cons, **failure modes** (what goes
wrong in use, not in theory), complexity, and a verdict. The verdict of every option except the
recommended one is `rejected: <reason>`. Prefer the simplest option that meets the drivers; reuse of
existing structure (`src/server/<area>/<name>.ts`, `src/web/<Name>View.tsx`) is an option worth
listing. An option that breaks a Forbidden or Mandated rule is listed only to say so, verdict
`rejected: breaks <rule>`.

Set the row's status to `proposed`, with the recommendation in `Choice`.

## Step 3: Challenge

Dispatch `aidlc-design-critic-agent` in **challenge** mode, one decision per dispatch (decisions are
independent, so dispatch them in parallel). Brief it with: the feature folder, `D-n`, the options
table, the recommended option, and `Conversation language: <the language of this conversation>`.
Do not tell it why you like the recommendation.

Write its verdict and strongest point under `### Against the favourite`, citing the critic and the
date. If the critic shows the recommendation is wrong, change the recommendation and say so; do not
bury it. Then present each decision with the recommendation and the critic's case side by side, and
stop.

## Step 4: The person chooses

Only when the person names an option, write under `### Choice`:
`Chosen by: <name> on <date>. Option <X>. Reason: <their reason, in their words where possible>.`
Set the status to `chosen`. A person may also defer a decision (`deferred`, with who decides and by
when); G2 cannot freeze a spec with an `open` or `proposed` decision.

## Step 5: ADR

For each `chosen` decision with `ADR needed: yes`, run `aidlc-adr-records` with the decision's
context, options and choice from the note (so the ADR is not justified after the fact), create it as
`proposed`, and write its ID (`ADR-nnnn`) in the row's `ADR` cell. The ADR becomes `accepted` only when
the Architect says so.

## Step 6: Check

```bash
python3 .claude/skills/aidlc-design-decisions/scripts/decisions_check.py --root aidlc/specs/NNN-slug
```

FAIL: duplicate or unknown status; a `Drives` ID that does not exist in the brief; a decision past
`open` with fewer than two options; a rejected option without a reason; a `chosen` decision with no
`Chosen by:` line; `ADR needed: yes` and chosen with no ADR, or an ADR file that does not exist; a
Tier 3 decision and no `construction/threat-model.md`. WARN: decisions still `open` or `proposed`;
no `Against the favourite` for a decision past `open`; an ADR still `proposed`; a `Drives` cell with no ID.

## Hand-off

The design note is the guide's **Design Note**: the chosen approach and the rejected alternatives. It
feeds `aidlc-architecture-design` (bigger features), `aidlc-diagrams`, the contract
(`aidlc-domain-api-design`, plus any project route-contract skill) and the unit spec (`aidlc-agent-spec`).
After G2 it is frozen; a changed decision goes through `aidlc-change-request` (R3).
