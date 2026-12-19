# HTML to Figma structure mapping

| HTML | Figma node | Properties |
|---|---|---|
| Root `data-figma-name` container | Frame (on named page) | Width from CSS, clip content, layout per flex |
| `display:flex` element | Frame with auto layout | direction, gap -> item spacing, padding, alignment |
| `<section>` / `<div>` with fill | Frame | Fill bound to color variable |
| `[data-component]` | Component (main) then Instances | Variant properties from `data-variant` |
| Text elements | Text | Text style per role; fill bound to text color variable |
| `<svg>` | Vector / frame of vectors | Keep named, 24px icon frames |
| `<img>` placeholder | Rectangle with fill | Name = alt text |
| `border` | Stroke | Weight and color variable |
| `border-radius` | Corner radius | Variable |
| `box-shadow` | Drop shadow effect | Effect style |
| `opacity` | Layer opacity | |

Sizing: `flex:1`/`width:100%` -> Fill; `fit-content` -> Hug; explicit px -> Fixed.

Naming: `Page / Section / Element`; components `Component` with variant property string `Type=Primary, State=Hover`.

Checks after sync: every top-level HTML frame exists once; no layer named Frame N / Rectangle N; no unbound colors where a token exists; text styles applied; component instances not detached.