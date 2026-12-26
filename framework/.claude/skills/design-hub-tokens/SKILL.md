---
name: design-hub-tokens
description: Designer skill, AI-DLC Phase 2 (Ideate), design track (design system). Ingest a team's Design Hub rules and design-system documentation and turn them into the single source of truth other design work relies on, made of a W3C-style tokens.json, generated CSS variables, a Figma-variables JSON, and a concise rules.md. Use whenever the user mentions Design Hub, design system, design tokens, style guide, brand guidelines, color/spacing/typography scales, theming or dark mode, or shares a design doc, link, Figma variables export or tokens file, even if they don't say "tokens". Run this before building or reviewing any HTML design when no tokens.json exists yet.
---

# Design Hub tokens and rules

Every other design skill in this set (HTML builder, Figma sync, review) reads the same files, so mistakes made here spread everywhere. The goal is to turn whatever the user has (doc, URL, screenshot of a style guide, Figma variables export, CSS file) into a faithful, machine-readable system, without inventing values.

## Where things live

Look for, or create, this folder in the working directory (ask the user if they keep it elsewhere):

```
design-hub/
  tokens.json     # source of truth, DTCG format ($value, $type), aliases as {group.name}
  tokens.css      # generated: :root custom properties (+ dark theme block if themes exist)
  figma-variables.json  # generated: ready for the Figma sync skill
  rules.md        # human rules: usage guidance, do/don't, component conventions, a11y
  components.md   # optional: component inventory, variants, states, anatomy
```

## Workflow

1. **Collect the sources.** Use what the user shared (files in the repo or attached, pasted text, URLs via web fetch, screenshots). If they have shared nothing yet, say what you need (colors, type scale, spacing/grid, radii, elevation, motion, breakpoints, component rules, a11y requirements) If they have no design system at all, run `aidlc-visual-direction`, which derives one from the product and lets them choose. `assets/starter-tokens.json` is only a clearly labeled placeholder for a throwaway. Never present starter values as their Design Hub.
2. **Extract faithfully.** Record each value exactly as the source states it. When the source gives a name and a purpose, keep both. Separate **primitive** tokens (`color.blue.600`) from **semantic** tokens (`color.action.primary` -> `{color.blue.600}`); components and pages should consume semantic tokens only. If the source only has primitives, propose semantic names and mark them as proposals.
3. **Flag, don't fix.** Contradictions, missing states (hover/disabled/focus), contrast failures between declared pairs, and values off the stated grid go into a "Gaps and conflicts" list for the user. Do not silently correct their system.
4. **Write `tokens.json`** (format below), then generate outputs:
   ```bash
   python3 .claude/skills/design-hub-tokens/scripts/tokens_build.py design-hub/tokens.json --out design-hub
   ```
   It writes `tokens.css` and `figma-variables.json` and prints warnings for unresolved aliases and invalid values.
   Then check the contrast of the pairs that meet on screen, in every theme (list them under `$pairs`; format in `aidlc-visual-direction/references/direction-template.md`):
   ```bash
   python3 .claude/skills/aidlc-visual-direction/scripts/direction_check.py --tokens design-hub/tokens.json
   ```
5. **Write `rules.md`**: short, imperative, grouped (Color, Type, Spacing & layout, Components, Motion, Accessibility, Content). Quote the Design Hub's own rules; add only clearly labeled inferences. This file is what the review skill grades against.
6. **Report**: what was captured, the gaps and conflicts, what you need the user to confirm.

## tokens.json format

```json
{
  "color": {
    "blue": { "600": { "$value": "#1d4ed8", "$type": "color" } },
    "action": { "primary": { "$value": "{color.blue.600}", "$type": "color",
                              "$description": "Primary buttons and links" } }
  },
  "spacing": { "base": { "$value": "4px", "$type": "dimension" },
               "4": { "$value": "16px", "$type": "dimension" } },
  "font": { "size": { "body": { "$value": "16px", "$type": "dimension" } },
            "family": { "sans": { "$value": "Inter, system-ui, sans-serif", "$type": "fontFamily" } } },
  "$themes": { "dark": { "color.action.primary": "{color.blue.400}" } }
}
```

- Types: `color`, `dimension`, `fontFamily`, `fontWeight`, `number`, `duration`, `shadow` (string), `string`.
- Token path becomes the CSS variable: `color.action.primary` -> `--color-action-primary`.
- `$themes.<name>` maps token paths to override values and becomes a `[data-theme="<name>"]` block plus a `prefers-color-scheme` mirror for `dark`.

## Principles worth following

- A token system's value is consistency, so prefer fewer, well-named tokens over exhaustive ones.
- Name by role (`color.text.muted`), not appearance (`color.gray.500`), at the semantic layer.
- Keep the type scale, spacing scale and radii as short lists so the review skill can check for off-scale values.
- If the user gives a Figma variables export, preserve collection and mode names; they map to groups and themes.
