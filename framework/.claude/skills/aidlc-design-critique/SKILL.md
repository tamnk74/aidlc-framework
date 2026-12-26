---
name: aidlc-design-critique
description: Designer skill, AI-DLC Phase 2 (Ideate) after the HTML designs, and on the running product in Launch. Judge whether a design is good, not only compliant, with a fresh-context critic that walks each key journey on the rendered screens against ten named principles (purpose, hierarchy, reduction, wording, feedback, recovery, consistency, effort, access, character), says what was seen and what is opinion, and ranks at most twelve findings DC-n for the Designer to decide. Use whenever the user asks for a design critique, UX review, heuristic evaluation, usability review, "is this design any good", "why does this feel off", "make it feel more polished", or before the G2 gate of a feature with a UI, even if they only say "what do you think of this screen?". For token and grid compliance use design-hub-review; for coverage use aidlc-design-traceability.
---

# AI-DLC design critique

Two checks already exist, and a poor design passes both: `design-hub-review` asks whether it follows the system,
`aidlc-design-traceability` whether every criterion is on a screen. This one asks whether a person can use it without
thinking about it. That is judgment, so it is done by someone who did not make the design, tied to evidence, and
decided by the Designer.

Owner: the Designer. Rules R1-R12: `.claude/skills/aidlc-workflow-status/references/framework.md`.

```
screens -> 1. See them -> 2. Critic -> 3. Merge and rank -> 4. Designer decides -> 5. Fix, look again -> check
```

## Step 1: See the screens

A critique of source code is a guess about a picture. Render each screen and state of `design/html/` (in Launch: the
running product) at the narrowest and the widest breakpoint of its spec, with whatever the session has: a browser
tool or the project's own Playwright. Save **one picture per state** in
`design/critique/` as `SCR-001-default-390.png`: in a picture of a whole page of states, one can cover another. Wait for the
fonts to load; if the design names a font it does not load, say so, or the critic judges the fallback. Use
invented data; never picture real personal data.

If nothing can render, continue from the HTML and write `html only` for those screens. The findings then can't cover
what only a picture shows, and the record says so. Never describe a screen as if you saw it.

## Step 2: The critic

Dispatch `aidlc-design-critic-agent` in **screens** mode. Brief it with: the feature folder, the pictures and HTML
files, the journeys in `design/flows.md`, the design brief, `design-hub/rules.md` and `design/visual-direction.md` if
they exist, `references/principles.md`, and `Conversation language: <the language of this conversation>`. Don't tell it
what you like, what was hard, or what you already suspect.

It walks each key journey as the persona, then judges the screens against the ten principles.

## Step 3: Merge and rank

Write `design/critique.md` from `references/critique-template.md`:

- Open every finding's evidence yourself. Drop one whose evidence is not there, and say how many you dropped.
- **Name what the person meets**, not the rule: "After Delete, the row is gone with no way back" and not "violates C6".
- **Basis** (`measured`, `seen`, `opinion`) and **severity** (`blocker`, `major`, `minor`) as `references/principles.md` defines
  them. At most **twelve** findings, most serious first: a list of forty gets none fixed.
- One cause, one finding, with every screen it touches.
- `## Keep` lists two or three things that work, so the fixes don't remove them.

What needs behaviour no criterion states is not a design fix: it goes to the Product Owner as an open question (R2).

## Step 4: The Designer decides

Show the findings, with your recommendation for each. For each one the Designer says `fix`, `accepted: <reason>
(<name>)` or `rejected: <reason> (<name>)`. Record only what they said (R4). In a run (`/aidlc-run`), don't stop here:
fix what is measured or seen, leave opinions `open`, and present those with the G2 pack.

## Step 5: Fix, and look again

Fix at the source: the spec for behaviour, `aidlc-html-design` for the screen, `design-hub/` for a value used
everywhere. Render again, look, and only then write `fixed`. One round is normal. If a second round finds new majors on
the same journey, the flow is wrong, not the pixels: go back to `aidlc-screen-specs`, or test it with `aidlc-prototype`.

```bash
python3 .claude/skills/aidlc-design-critique/scripts/critique_check.py --root NNN
```

FAIL: a designed screen missing from `## Seen`, or one that does not exist; a named picture that is not there; a finding
with no evidence, or with an unknown principle, basis or severity; an opinion marked blocker; an open or unfixed blocker
or major; an acceptance or rejection with no name. WARN: screens judged from HTML only; more than twelve findings; no `## Keep`.

## In Launch

Run it on the running build beside `aidlc-design-traceability` verify mode, and write `qa/design-critique.md`
(`--file qa/design-critique.md`). Verify mode owns "does it match the design?". This owns "does it work now that the
data, the delays and the errors are real?". A finding that breaks a criterion is also logged as a defect.

## Limits

This does not replace people using the product. A critic predicts trouble; `aidlc-prototype` sessions show it.
Whatever needs assistive technology or lived experience is handed to a person, not simulated.
