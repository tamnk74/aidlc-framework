---
name: aidlc-ui-quality
description: Developer skill, AI-DLC Phase 3 (Develop), and evidence for Gate G3 when a change touches the interface. Review built UI code for accessibility, focus, forms, motion, long content, URL state, wording and component structure, first with a script that reports file:line on the lines the change added, then in the running app at three widths by keyboard, saying plainly what was not measured. Has extra rules for React, read only when the project uses React. Use whenever the user asks to review UI or frontend code, check accessibility, a11y or WCAG of a component or page, clean up a component full of boolean props, asks why a page is slow to appear or janky, or before a pull request that changes a screen, even if they only say "check this component". For an HTML design rather than the built app use design-hub-review.
---

# AI-DLC UI quality

A screen can match its design and still trap the keyboard, lose what was typed, or break on a long name. Those defects
live in the code, not in the design, and general code review passes over them. This skill looks for exactly those.

Owner: the Developer. Rules R1-R12: `.claude/skills/aidlc-workflow-status/references/framework.md`. The project's
`design-hub/rules.md` and `CLAUDE.md` win over every rule here.

```
the change -> 1. Script -> 2. Read against the rules -> 3. Run it -> 4. Report -> 5. Fix and re-run
```

## Step 1: The script

```bash
python3 .claude/skills/aidlc-ui-quality/scripts/ui_check.py --base main      # the lines this change added
python3 .claude/skills/aidlc-ui-quality/scripts/ui_check.py src/web          # everything in a folder
```

It reads HTML, JSX/TSX, Vue, Svelte, Astro and CSS. FAIL is for what is broken for somebody: an image with no `alt`, a
field with no label, a control with no name, a focus outline removed with nothing in its place, blocked zoom or paste,
no `lang`. WARN is for what is usually wrong and sometimes right. It reads text, not a running page: it can miss a
label that another file supplies. When it is wrong, say why on the line above, and the finding goes away:

```
/* ui-check: ignore click-div: the backdrop only repeats the Close button */
```

An ignore with no reason does not count. Never add one to get past a gate (R8).

## Step 2: Read against the rules

Read `references/ui-rules.md` against the changed screens: the parts a script can't decide. If `package.json` has
`react`, also read `references/react-rules.md`, and only the React version in use. For another framework, use its own
documentation and the general rules. Report only what applies: twelve real findings beat a checklist read aloud.

Take performance in this order, because the first two usually hide the rest: requests that wait for each other for no
reason, then the amount of code sent, then layout shifts, then re-rendering. Measure before proposing memoisation.

## Step 3: Run it

Open the changed screens in the running app, on a free port, never an instance someone else is using. Use the
browser tool the session has, or the project's Playwright. If the project has an accessibility engine such as
axe-core, run that too. Don't add a dependency for this without asking.

| Check | How | Counts as good |
|---|---|---|
| Keyboard | Do the task with Tab, Shift+Tab, Enter, Space, Esc and arrows only | every control reached in reading order, focus always visible, nothing traps, focus returns when a dialog closes |
| Widths | 320, 768 and 1280 px | no sideways scroll, nothing cut off or covered |
| Zoom and text | 200% | still usable |
| States | slow, failed, empty, very long and very many | each matches its screen spec |
| Motion | with reduced motion on | no movement that isn't needed |
| Target size | measure the small ones | at least 24 by 24 px, or the larger size in the project's rules |

Give each one `pass`, `fail` with evidence, or `not measured` with the reason. **Not measured is never a pass**: with no
browser, all six are not measured, and the report says so. What a screen reader really says, and whether people understand it, is for
a person: list the flow to try.

## Step 4: Report

Add a `## UI` section to the `aidlc-code-review` report: the script's result, the six checks, then findings as
`file:line`, what the person using it meets, and the fix. Severity as in that skill:

- **Blocker:** someone cannot finish the task, or a criterion or accessibility NFR is not met.
- **Major:** they can, with trouble; or a state in the spec is missing.
- **Minor:** polish.

A behaviour the spec does not describe is a question for the Designer or the Product Owner, not something to add (R2, R12).

## Step 5: Fix and re-run

Fix the cause, in the shared component when there is one, then run steps 1 and 3 again for what changed. When the same
finding comes back in a third change, give it to `aidlc-learn-loop` as a candidate rule.

At G3 the pack runs the script on the change and shows findings as WARN, for the reviewer to weigh. In Launch, the
Designer's verify mode (`aidlc-design-traceability`) compares the build with the design; it doesn't repeat this.
