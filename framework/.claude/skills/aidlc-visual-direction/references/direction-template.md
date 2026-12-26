# Templates

## design/visual-direction.md

```markdown
# Visual direction: <feature or product>
Status: Draft

**Subject:** <what it is about, in its own world>
**Audience and setting:** <who, device, how often, state of mind>
**Job of the main screen:** <the one thing it makes easy>
**Material:** <five to ten things from that world>
**Fixed already:** <logo, brand colour, level of accessibility, themes, languages; or "nothing">

## VD-A: <name>
**Comes from:** <the item of the material or the fact in the brief>
**Memorable:** <the one thing, and where it appears>
**Colour:** <values and their jobs>
**Type:** <families, their jobs, the licence>
**Layout:** <density, alignment, structure>
**Motion:** <what moves, on which action>
**Given up:** <what this direction is worse at>

## VD-B: <name>
(the same lines)

## Choice
Recommended: VD-<X>, because <reason>.
```

When the person has chosen, add the line `Chosen by: <name> on <date>. VD-<X>. Reason: <their words>` under `## Choice`
and set `Status: Decided on <date>`.

## design/directions/a.tokens.json

The `design-hub-tokens` format. These colour roles are required, because every interface has them; add others as
needed. `$pairs` lists what meets on screen as `[foreground, background, kind]`, where kind is `text` (4.5:1),
`large` (24px, or 19px bold: 3:1) or `ui` (control edges, focus ring, icons that carry meaning: 3:1). Every pair is
checked in the default theme and in each of `$themes`.

```json
{
  "color": {
    "surface": { "default": { "$value": "#ffffff", "$type": "color" }, "page": { "$value": "#eef1f2", "$type": "color" } },
    "text": { "default": { "$value": "#17252d", "$type": "color" }, "muted": { "$value": "#4a5a64", "$type": "color" },
              "on-action": { "$value": "#ffffff", "$type": "color" } },
    "action": { "primary": { "$value": "#1b4a9c", "$type": "color" } },
    "border": { "control": { "$value": "#74848d", "$type": "color" } },
    "focus": { "$value": "#1b4a9c", "$type": "color" },
    "status": { "error": { "$value": "#a3241c", "$type": "color" } }
  },
  "font": { "family": { "ui": { "$value": "Atkinson Hyperlegible Next, sans-serif", "$type": "fontFamily" } },
            "size": { "body": { "$value": "17px", "$type": "dimension" } } },
  "spacing": { "base": { "$value": "4px", "$type": "dimension" } },
  "$pairs": [
    ["color.text.default", "color.surface.default", "text"],
    ["color.text.default", "color.surface.page", "text"],
    ["color.text.muted", "color.surface.default", "text"],
    ["color.text.on-action", "color.action.primary", "text"],
    ["color.status.error", "color.surface.default", "text"],
    ["color.border.control", "color.surface.default", "ui"],
    ["color.focus", "color.surface.default", "ui"]
  ]
}
```

These values show the format. They are nobody's direction: replace all of them.
