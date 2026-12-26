# How to choose a direction

Judgment for step 2. None of it overrides the user's words, a brand guide or `design-hub/rules.md`.

## Defaults to notice

These looks are fine when the subject asks for them. They are a problem when they arrive by themselves, because
they then arrive for every product. If a direction has two or more, say what in the subject calls for them, or change it.

| Default | Why it reads as nobody's choice |
|---|---|
| Indigo-to-purple gradient, or the stock `#2563eb` / `#3b82f6` blue as the accent | the most repeated accent there is |
| Cream background, high-contrast serif headline, terracotta accent | the usual second attempt at "not generic" |
| Near-black background with one neon accent | the usual third |
| Inter, Roboto, Arial or the system font with no reason given | chosen by not choosing |
| Everything in identical rounded cards with the same soft grey shadow | grouping with no information in it |
| A small all-caps label above every heading; numbered 01 / 02 / 03 markers on things that are not a sequence | structure that encodes nothing |
| Hero with a large number, a small label and three statistics | a template's answer to "what goes first?" |
| Every section fades and slides up as it scrolls in | motion that answers no action |
| Emoji as icons | differ per device, cannot take a token colour |

## Colour

- Four to six named colours, each with a job: page, surface, text, quiet text, action, and at most one accent kept
  for the memorable thing. A colour with no job goes.
- One meaning per colour on every screen. If red is an error, the brand's red is not also the delete button's hover.
- Choose the neutrals on purpose (warm, cool, tinted towards the action colour): they cover most of the screen.
- A dark theme is its own set of choices, not an inversion: lower the saturation, raise surfaces by lightness rather
  than by shadow, and check every pair again.
- Never by colour alone: status also has a word, a shape or an icon.

## Type

- One family or two. Two must differ clearly and each needs a job ("serif always means: this text is from your file").
- Interface text needs legible small sizes, distinct `I l 1` and `O 0`, tabular figures when numbers are compared,
  and every script the product's languages use. Check diacritics in real words before falling for a display face.
- Body at 16px or more, line height about 1.5, lines of 45 to 75 characters. A ratio of about 1.2 suits dense tools,
  1.25 to 1.33 suits reading and marketing pages. Fewer sizes, further apart, beat many close ones.

## Layout and density

- Set density from use: all-day expert tools 8 to 16px gaps and small steps; occasional tasks 16 to 32px and one
  thing at a time; marketing more.
- The space between groups is larger than the space inside them. That, not boxes, does most of the grouping.
- Radius, border and shadow follow hierarchy: what floats has a shadow, what does not has none.
- Name the alignment: one strong left edge is a decision, centred everything is usually the lack of one.

## Motion

- Motion answers an action and shows what changed: opened, moved, saved. One orchestrated moment at most without a click.
- 100 to 200ms for small feedback, 200 to 300ms for panels and dialogs; leaving is a little faster than arriving.
- Animate `transform` and `opacity`. Under `prefers-reduced-motion`, show the end state at once.

## The last pass

Take one thing away from each direction. If nothing is lost, it was decoration.

## Sources

Ideas studied for this guide, restated here in our own words; nothing is installed from them or read at run time:
Anthropic `frontend-design`; `ui-ux-pro-max` (nextlevelbuilder); the Bencium UX designer and design-audit skills;
WCAG 2.2. Found through Snyk's "Top Claude Skills for UI/UX Engineers" (2026).
