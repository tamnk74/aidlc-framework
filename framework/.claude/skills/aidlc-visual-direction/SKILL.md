---
name: aidlc-visual-direction
description: Designer skill, AI-DLC Phase 2 (Ideate), design track, when the project has no design system yet. Derive two or three visual directions from the product's own subject, audience and main job, each as a token file and one real screen shown side by side, check the contrast of every colour pair in every theme with a script, and let a person choose; the choice becomes the project's tokens and rules. Use whenever the user asks for a look and feel, visual identity, art direction, colour palette, font choice, theme, moodboard or style, says a design looks generic, templated or AI-made, or starts a UI with no design system, even if they only say "make it look good". Not for a project whose design system already decides these.
---

# AI-DLC visual direction (Phase 2: Ideate)

With no design system, a look gets picked by accident: the model's favourite font, the usual blue, the same
rounded cards. It works, and it says nothing about this product. This skill makes the look a decision with a
reason, like any other decision in the framework: options, a check, and a person who chooses.

Owner: the Designer (`.claude/agents/aidlc-designer-agent.md`). Rules R1-R12:
`.claude/skills/aidlc-workflow-status/references/framework.md`.

```
design brief -> 1. Subject -> 2. Directions -> 3. Specimens -> 4. Check -> 5. Person chooses -> 6. Tokens and rules
```

**Skip it** when `design-hub/tokens.json`, `[design] tokens` in `aidlc/config.toml` or a brand guide already
settles colour and type: use `design-hub-tokens` instead. The user's own words about the look always win over
anything here, including when they ask for something this skill calls a default.

## Step 1: The subject

From `design/design-brief.md` and the stories, write at the top of `design/visual-direction.md` (format in
`references/direction-template.md`):

- **Subject:** what the product is about, in its own world. "Checking what a contract says", not "a SaaS dashboard".
- **Audience and setting:** who, on what device, how often, in what state of mind. Eight hours a day and twice a
  year need different densities.
- **The job of the main screen:** the one thing it must make easy.
- **Material:** five to ten concrete things from that world: objects, papers, signs, units, words people there use.
  Directions come from this list. If it is thin, ask the user one question about it.
- **Fixed already:** logo, brand colour, accessibility level, themes, languages (the scripts the fonts must cover).

## Step 2: Two or three directions

Read `references/direction-guide.md` first: how to choose type, colour, density and motion, and the common
defaults to notice. Each direction is `VD-A`, `VD-B`, `VD-C` and states:

- **Comes from:** the item of the material, or the fact in the brief, that it is built on.
- **Memorable:** the one thing a person would remember. One place only; everything around it stays quiet.
- **Colour, type, layout, motion:** the values and why, a line each.
- **Given up:** what this direction is worse at. A direction with no cost was not thought through.

Start each one from the subject, not from the previous one with other colours. Then test each: *would I have
proposed this for a different product in the same category?* If yes, it is a default. Change it and note what changed.

A tool used all day earns its character through type, density and precision, not through decoration.

## Step 3: Specimens

For each direction, in `design/directions/`:

- `a.tokens.json`: the tokens, in the `design-hub-tokens` format, plus `$pairs`, the colours that meet on screen
  (`references/direction-template.md` has the roles every file needs).
- `a.tokens.css`: generated, never typed: `python3 .claude/skills/design-hub-tokens/scripts/tokens_build.py a.tokens.json --out <temp folder>`, then keep its `tokens.css`.
- `a.html`: **the product's main screen**, with real content from the stories, using only those tokens. Include a
  form field, a primary and a secondary button, an error, an empty state and one dense area. Same content in every
  specimen, so the person compares looks and not features. No swatch boards: a palette is judged in use.

Then `index.html`, which shows them side by side. Look at each one rendered, at phone and desktop width, when the
session has a browser; if it has none, say they were not seen rendered.

## Step 4: Check

```bash
python3 .claude/skills/aidlc-visual-direction/scripts/direction_check.py --root NNN
```

FAIL: a missing colour role; a `$pairs` pair under its contrast in **any** theme (text 4.5:1, large text and
control edges 3:1); an alias that resolves to nothing; fewer than two directions; a direction with no `Comes from`,
`Memorable` or `Given up`, or with no specimen; a choice with no `Chosen by:`. WARN: a common default font; body
text under 16px; two directions with nearly the same hue and the same font.

`--tokens design-hub/tokens.json` runs the colour checks on any token file, at any time.

## Step 5: The person chooses

Show the index and, per direction, one line on where it comes from and one on what it gives up. Recommend one and
say why. Then **stop**. They may mix ("A with the type of B"): build that mix and check it again. Write
`Chosen by: <name> on <date>. VD-<X>. Reason: <their words>` only when they said it (R4).

In a run (`/aidlc-run`) this is a round of its own: `aidlc_run.py asked --round extra --items "visual direction"`.

## Step 6: Make it the system

1. Copy the chosen token file to `design-hub/tokens.json` and build it with `design-hub-tokens`.
2. Write `design-hub/rules.md`: how to use the choices, the memorable element and **where it may not appear**, button
   and message wording (sentence case or title case, once and for all), motion, and the defaults ruled out.
3. Set `[design] tokens = "design-hub/tokens.css"` in `aidlc/config.toml`, so the checkers read it.
4. Leave the other directions in `design/directions/` as evidence. Next: `aidlc-screen-specs`.

## Boundaries

- One direction per product, not per feature. A later feature uses `design-hub/`; changing the direction is a
  decision for the Design lead, recorded as an ADR.
- Never present a real brand's identity as the product's own, and don't copy one site's look.
- Use fonts whose licence allows it, and name the licence in `rules.md`.
