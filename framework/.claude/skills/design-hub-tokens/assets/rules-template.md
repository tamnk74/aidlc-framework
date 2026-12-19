# Design Hub rules (fill from the real source)

## Color
- Use semantic tokens only (`--color-action-primary`), never raw hex in components.
- Text/background pairs meet WCAG AA (4.5:1 body, 3:1 large text and UI).

## Typography
- Sizes come from the type scale only. One sans family unless the hub says otherwise.

## Spacing and layout
- 4px base unit; padding, margin and gap are multiples of it.

## Components
- Every interactive component has default, hover, focus, active, disabled states.

## Accessibility
- Visible focus ring; touch targets at least 44x44px; images have alt text.

## Naming
- Frames: `Page / Section`; components: `Component / Variant=Value`.
