---
name: design-hub-html-builder
description: Designer skill, AI-DLC Phase 2 (Ideate), design track (design system). Build screens, pages, components, landing pages, dashboards and UI mockups as a single HTML file that strictly follows the team's Design Hub design system (tokens, spacing grid, type scale, component rules) and is structured so it converts cleanly to Figma. Use whenever a designer asks to design, mock up, prototype or lay out a screen, page, flow or component in HTML, mentions Design Hub or design system compliance, or wants a design they can later sync to Figma, even if they only say "make a design for...".
---

# Design Hub HTML builder

Designers use HTML here as a design medium: fast to iterate, real to review, and convertible to Figma. Two things make that work: the HTML must consume the design system (so it is on-brand by construction) and its structure must map to Figma's model (frames, auto layout, components, variables). Everything below serves one of those two goals.

## Before writing any HTML

1. **Load the system.** Look for the tokens CSS (or `tokens.json`) in `design-hub/` and `design-hub/rules.md`. If missing, use the design-hub-tokens skill to create them from whatever the user has; if the user has shared nothing yet, ask for the Design Hub source rather than inventing a look. Read `rules.md` fully: its rules beat any default taste of yours, including general frontend-design guidance. Use aesthetic judgment only inside the space the system leaves open (layout, hierarchy, composition, content).
2. **Clarify the brief in one short round** if needed: who the screen is for, the goal of the screen, the key content and states, target breakpoints. Skip what the user already said.

## Rules for the HTML

**Use the system, only the system**
- Inline the full contents of the tokens CSS in the file's `<style>` (the file must be self-contained). Every color, space, radius, font size, family, shadow and duration in the rest of the CSS is a `var(--token)`. No raw hex, rgb, or ad-hoc px values for these. This is what lets Figma variables bind and lets the review skill pass.
- Prefer semantic tokens (`--color-text-muted`) over primitives (`--color-neutral-700`).
- If the design needs a value the system lacks, don't invent it silently: use the closest token, and list the gap in your reply as a proposed new token.
- Support themes if the tokens define them (`data-theme`), and check both.

**Structure for Figma conversion** (full mapping in `references/figma-friendly-html.md`)
- Build layout with flexbox (and simple grid): this becomes auto layout. Spacing via `gap` and `padding`, not margins between siblings or spacer elements.
- Name layers: put `data-figma-name="Page / Section"` on each top-level frame and section, and `data-component="Button"` plus `data-variant="Type=Primary, State=Hover"` on reusable pieces. Use the same name for the same component everywhere.
- Build each reusable component once as a class, then reuse it; show non-default states (hover, focus, disabled, error, empty, loading) in a visible "States" section when the screen includes interactive components.
- Wrap each screen/breakpoint in its own root container with explicit width (e.g. 1440, 768, 390) when multiple breakpoints are requested, so each becomes a Figma frame.
- Avoid effects Figma can't represent faithfully: CSS filters other than blur, `mix-blend-mode`, complex `clip-path`, pseudo-element content that carries meaning, CSS animations as the only way to see a state, and `position: fixed/sticky` for core layout. Use inline SVG for icons and illustrations, with `<title>`.
- No external images or fonts unless the system specifies them; use placeholders (a token-colored block with a label) for photos.

**Quality**
- Semantic HTML (`header`, `nav`, `main`, `section`, `button`, `label`), one `h1`, no skipped heading levels, `lang` set, `alt` text, visible `:focus-visible` style, touch targets 44px or larger, contrast per the rules.
- Realistic copy, not lorem ipsum, so hierarchy decisions are real.
- Responsive with the system's breakpoints.

## Output

Write one file to `design-hub/screens/<descriptive-name>.html` (or the path the user names; inside AI-DLC, aidlc-html-design sets `aidlc/specs/NNN-slug/design/html/`), then run the audit if the review skill's script is available (see design-hub-review) and fix findings before delivering. When this session supports publishing artifacts, publish the page so the designer can open and share it; otherwise present the file. Reply in a few lines: what was built, the frames/breakpoints included, any token gaps proposed, and the suggested next step (sync to Figma with design-hub-figma-sync).