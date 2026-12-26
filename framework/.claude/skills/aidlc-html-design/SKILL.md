---
name: aidlc-html-design
description: Designer skill, AI-DLC Phase 2 (Ideate), design track. Build HTML designs, one self-contained file per screen plus an index, directly from AI-DLC screen specs and user stories, with every element and state traceable to a story and acceptance criterion through data attributes. Follows the Design Hub design system and Figma-friendly structure when those skills or files exist. Use whenever the user wants to create, build or generate the HTML design, prototype or mockups for analyzed requirements, screens from specs, or the designs for a unit of work, even if they only say "design it" after requirements analysis.
---

# AI-DLC HTML design from screen specs

The design is built from the spec, not from imagination. Each screen file carries the story and acceptance-criteria IDs it implements, so a reviewer can verify coverage mechanically instead of by feel, and a developer or Figma sync can see why each element exists.

## Inputs

- `aidlc/specs/NNN-slug/design/screens/**/*.md` (specs), `flows.md`, `design-brief.md`
- `aidlc/specs/NNN-slug/inception/user-stories.md` (for criteria text and IDs)
- Design system: the design-hub tokens CSS and `design-hub/rules.md` if present. If the design-hub-tokens / design-hub-html-builder skills are available, follow them for token usage and Figma-friendly structure; their rules take priority over defaults here. If no design system exists, run `aidlc-visual-direction` first; don't silently invent a brand.
- If specs are missing, run aidlc-screen-specs first.

## Build rules

1. **One file per screen** at `aidlc/specs/NNN-slug/design/html/<SCR-id>-<slug>.html`: self-contained (inline CSS and JS, no external assets), semantic HTML, `lang`, viewport meta, one `h1`.
2. **Tokens only.** Inline the tokens CSS and use `var(--token)` for color, spacing, radius, type, shadow. No raw hex or off-grid px. Missing token needs go in your reply as proposed tokens.
3. **Traceability attributes** (these are what the checker reads):
   - `data-screen="SCR-001"` on the root frame
   - `data-story="US-001"` on the section/element that serves a story (space-separated for several)
   - `data-ac="US-001.1 US-001.2"` on the element or state that realizes each acceptance criterion
   - `data-state="default|loading|empty|error|success"` on each state frame
4. **Show the states.** Render default as the main frame, then each additional state from the spec as its own labeled frame below it in the same file ("State: Empty"), not hidden behind JavaScript, so all states can be reviewed and later converted to Figma. Add small JS only for genuine interactions (menus, tabs, validation demo).
5. **Figma-friendly structure.** Flexbox layout with `gap`/`padding`, `data-figma-name="Orders / Default / 1440"`, `data-component` and `data-variant` on reusable parts, inline SVG icons, no effects Figma can't map.
6. **Real content** from the spec, including realistic data and the long/empty cases.
7. **Breakpoints.** Provide each breakpoint listed in the spec as a frame of explicit width (or fully responsive CSS plus a note), consistent with the design-hub rules.
8. **Accessibility as designed.** Labels, visible `:focus-visible`, contrast, 44px targets, alt text, no color-only status.

Don't add features that no story asks for. If a screen needs something the spec lacks, add it to "Open questions" rather than building it quietly.

## After building

1. Create the index: `python3 .claude/skills/aidlc-html-design/scripts/build_index.py aidlc/specs/NNN-slug/design/html` writes `index.html` with links and the stories each screen serves.
2. Render every screen and look at it before anyone else does, when the session has a browser: what is cut off, crowded, or louder than it should be? Fix that first. Then run `aidlc-design-critique`.
3. Run the coverage check from aidlc-design-traceability (mode A), fix gaps, and re-run until `Result: PASS`.
4. Deliver: present or publish the index and screens (publish them as artifacts when the session supports it; otherwise present the files). Reply with the screens built, stories and criteria covered, token gaps, and the suggested next step: design-hub-review for the system check, then design-hub-figma-sync.

For large sets, build and confirm the first screen with the user, then continue; it surfaces direction problems before they multiply.