# HTML patterns that convert well to Figma

| HTML/CSS | Figma result | Guidance |
|---|---|---|
| `display:flex; flex-direction:column/row` | Auto layout vertical/horizontal | Use for all stacks and rows |
| `gap`, `padding` | Item spacing, padding | Tokenize; avoid sibling margins |
| `justify-content`, `align-items` | Primary/counter axis alignment | Use `space-between` sparingly |
| `flex:1` / `width:100%` | Fill container | Fixed sizes use explicit px tokens |
| `width: fit-content` | Hug contents | Default for buttons, chips |
| `var(--color-*)` | Variable bound to fill/stroke | Never hard-code |
| `border-radius: var(--radius-md)` | Corner radius variable | |
| `box-shadow: var(--shadow-*)` | Effect style | One token per elevation |
| `font-size/weight/line-height` tokens | Text style | Define a text style per role (heading-1, body, caption) |
| `data-figma-name` | Layer name | `Page / Section / Element` |
| `data-component` + `data-variant` | Component + variant properties | `Property=Value, Property=Value` |
| inline `<svg>` | Vector | Keep paths simple, 24px icon grid |
| `position:absolute` in `position:relative` | Absolute-positioned child | Only for badges, overlays |

Avoid: `mix-blend-mode`, backdrop filters, `clip-path` beyond rectangles/circles, text gradients, `::before/::after` carrying content, viewport units for sizing inside frames, animations as the only state display.

Layer naming example:
```html
<main data-figma-name="Checkout / Desktop 1440">
  <section data-figma-name="Order summary">
    <button class="btn btn--primary" data-component="Button" data-variant="Type=Primary, State=Default">Pay now</button>
```