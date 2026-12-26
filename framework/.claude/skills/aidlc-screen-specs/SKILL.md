---
name: aidlc-screen-specs
description: Designer skill, AI-DLC Phase 2 (Ideate), design track. Convert a validated design brief and AI-DLC user stories into information architecture, user flows (Mermaid), a screen inventory, and a per-screen spec with components, content, states and acceptance criteria mapped to each story. Use whenever the user wants sitemap, user flows, screen list, screen specs, wireframe specs, UX specification or "what screens do we need" from analyzed requirements or user stories, before building HTML designs, even if they only say "plan the screens".
---

# AI-DLC screen specs

A screen spec is the contract between requirements and the HTML design: it says what each screen must contain and do, in terms of the stories it serves. Writing it before pixels exist prevents the two common failures, screens with no story behind them and stories with no screen. Every acceptance criterion should land on something a viewer can see (an element or a state).

## Inputs

`aidlc/specs/NNN-slug/design/design-brief.md` (from aidlc-design-brief) plus `aidlc/specs/NNN-slug/inception/user-stories.md` and `units-of-work.md`. If the brief is missing, run aidlc-design-brief first or ask the user to confirm the scope you would assume.

## Stage 1: Structure, then validate

Produce `aidlc/specs/NNN-slug/design/flows.md` with:

1. **Sitemap / information architecture** for the in-scope units (a nested list or Mermaid graph).
2. **User flows**, one Mermaid flowchart per key journey from the brief, including decision points and the main failure paths (e.g. validation error, permission denied, empty result). Label steps with story IDs.
3. **Screen inventory table**: `SCR-001`, name, unit, stories served, priority (highest priority among them), breakpoints, entry points. Screens and states are different things: an error or empty view is a state of a screen unless it is a separate destination.

Rules for the inventory: every Must story appears on at least one screen; every screen serves at least one story; split a screen that serves unrelated stories, merge ones that are just steps of one form unless the flow needs separate pages. List stories that need no UI as "no screen (reason)"; aidlc-design-traceability and `aidlc_trace.py` read that phrase and show the story as n/a instead of a gap.

Show the flows and inventory to the user and ask for confirmation before writing detailed specs: reshaping a spec set is expensive, reshaping an inventory is cheap.

## Stage 2: Per-screen specs

After confirmation, write `aidlc/specs/NNN-slug/design/screens/<unit>/<SCR-id>-<slug>.md` for each screen using `references/screen-spec-template.md`. Key rules:

- **Acceptance criteria mapping.** For each story served, copy its Given/When/Then criteria with their IDs (`US-001.1`, `US-001.2`, numbered in order) and state the element or state that realizes each. Negative-path criteria become error or edge states.
- **Required states.** Consider default, loading, empty, error, success, partial/long-content, disabled/permission-limited. Include each that applies and say why a state is skipped.
- **Interactions.** For each action on the screen: what shows at once, what shows when it worked, when it failed, and how to undo it. Read `references/interaction-patterns.md` for forms, destructive actions, lists, waiting and wording, and take only what the screen needs.
- **Real content.** Write actual labels, headings, button text, helper text, and error messages. Use realistic data, including a long name and an empty list case where relevant.
- **Components, not styles.** Name components (Button/Primary, Input/Text, Table) and their variants. Visual styling comes from the design system in the HTML step.
- **Responsive and accessibility notes** per screen (layout change at breakpoints, focus order, labels, announcements for async changes).
- **Open questions** that block the screen, with owner.

Keep each spec to what a designer needs; don't write implementation details or pick frameworks.

## Finish

Report: screens specified, stories covered vs not, open questions. Suggest the next step: aidlc-html-design for the first unit.