---
name: aidlc-design-traceability
description: Designer skill, AI-DLC Phase 2 (Ideate) and Phase 4 (Launch). Prove that the design covers the spec, and later that the built product matches the design. Design mode checks that every acceptance criterion maps to a screen spec and to an HTML element (data-ac) and writes design/traceability.md with Result PASS or FAIL for the Spec Freeze gate. Verify mode compares the running product with each screen and state, recording MATCH or MISMATCH per screen in qa/design-review.md. Use whenever the user asks for design coverage, design traceability, "does the design cover every story", design sign-off, design QA, design review of the built app, visual acceptance, or pixel check against designs, even if they only say "check the design".
---

# AI-DLC design traceability

Spec-driven design means the spec, not taste, decides what a screen must show. This skill closes the
loop twice: before build (does every acceptance criterion have a designed element?) and after build
(does the product on screen match what was designed?). The first is mechanical, the second is a
designer's judgment backed by evidence.

## Mode A: design coverage (before Spec Freeze)

1. **Run the check.**
   ```bash
   python3 .claude/skills/aidlc-design-traceability/scripts/design_trace.py --root NNN --unit UOW-1 \
     --out aidlc/specs/NNN-slug/design/traceability.md
   ```
   Drop `--unit` to check every unit; add `--all-priorities` to include Should and Could
   stories. It reads the screen specs, the `data-screen` and `data-ac` attributes in the HTML, and
   stories marked "no screen" or "no UI" in `flows.md` or the brief. It writes a matrix
   (AC → screen spec → HTML) ending with `Result: PASS` or `Result: FAIL`. The G2 pack runs the script again, so an old file cannot
   pass for a changed design. A project that builds its screens straight in code writes `No HTML designs: <why>` in `design/design-brief.md`;
   screen specs are then enough, and the design lead accepts by name that nobody saw the screens first.
2. **Fix the gaps at their source.** No screen spec → aidlc-screen-specs. Specified but not built, or
   no `data-ac` element → aidlc-html-design. An ID the stories don't know → the design drifted from
   the requirements; ask the Product Owner (R2, R3), don't rename the AC yourself.
3. **Re-run until PASS**, or list each remaining gap as a risk for the G2 gate pack.
4. **Judgment pass** the script can't do: does the element actually satisfy the criterion's "Then"?
   Is every negative-path criterion shown as an error or edge state? Note findings under the matrix.

`Result: PASS` plus a clean design-hub-review are the design track's evidence for G2. The design lead
approves.

## Mode B: verify the built product (Launch)

Run when QA starts test execution on a build that has UI.

1. For each in-scope screen and state in `aidlc/specs/NNN-slug/design/html/`, open the running product at the
   matching route (in this repo, zones are reached through the web shell; see `CLAUDE.md`). Use
   Playwright or the browser tools when available to capture each state; otherwise ask the user for
   screenshots. Don't read source code to decide; judge what renders.
2. Compare content, structure, states, responsive breakpoints and accessibility basics (labels,
   focus, contrast) with the design. Ignore differences the design system allows.
3. Write `aidlc/specs/NNN-slug/qa/design-review.md` from `references/design-review-template.md`: one row per
   screen and state, `MATCH` or `MISMATCH`, evidence (screenshot path, viewport), and for each
   mismatch the AC affected and a severity using the QA scale (Critical, Major, Minor, Trivial).
4. Each mismatch that breaks an AC is also logged as a defect through aidlc-test-execution so it is
   tracked to closure. A deviation the designer accepts is marked `ACCEPTED` with who accepted and why
   (R4). Only the designer closes a mismatch (R7).

## Boundaries

- Don't edit requirements or test cases. Don't tell developers how to fix the code; describe the
  visible difference and the design it should match.
- A design that is clearly wrong against the AC is a design fix (back to aidlc-html-design) or a
  change request, not a silent edit of the matrix.
