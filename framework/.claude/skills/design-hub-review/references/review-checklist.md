# Judgment checklist (beyond the script)

**System fit**
- Semantic tokens used, not primitives, in components?
- Any visual pattern that duplicates an existing component instead of reusing it?
- Both themes checked if the system has them?

**Components**
- Every interactive component shows default, hover, focus, active, disabled; inputs also error and empty.
- Variants follow the naming `Property=Value`.
- Component anatomy and spacing match `components.md`.

**Hierarchy and layout**
- One clear primary action per view; heading levels reflect structure.
- Consistent alignment and rhythm; spacing between groups larger than within groups.
- Responsive behavior defined for each system breakpoint.

**Content**
- Labels, capitalization, tone, and error message style follow the content rules.
- No placeholder text left; realistic lengths tested (long names, empty lists).

**Accessibility (beyond script)**
- Logical tab and reading order; link text meaningful; color not the only signal; motion respects reduced-motion.

**Figma readiness**
- Frames and components named via `data-figma-name` / `data-component`.
- Layout built with flex/gap/padding; no layout that depends on fixed/sticky or unsupported effects.
