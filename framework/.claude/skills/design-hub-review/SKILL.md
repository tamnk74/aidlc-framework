---
name: design-hub-review
description: Designer skill, AI-DLC Phase 2 (Ideate), design track (design system). Audit an HTML design (or a described Figma design) against the team's Design Hub rules and design-system tokens, and return a prioritized, fixable report. Checks hard-coded colors, off-grid spacing, off-scale type, color contrast, accessibility basics, component and naming conventions, and Figma-readiness. Use whenever the user asks to review, check, audit, QA, lint or validate a design, asks if a design follows the design system or Design Hub rules, wants to fix design inconsistencies, or before syncing a design to Figma, even if they only say "does this look right?".
---

# Design Hub review

A design review is only useful when every finding is specific, rule-based and fixable. This skill combines a deterministic script (for the mechanical checks, which should never be eyeballed) with judgment against `rules.md` (for the checks that need reading comprehension).

## Workflow

1. **Load the rules.** Find `design-hub/tokens.json` and `design-hub/rules.md`. If absent, say the review can only cover generic accessibility and structure, and offer to create them with design-hub-tokens. Don't invent rules.
2. **Run the audit script** on the HTML file:
   ```bash
   python3 .claude/skills/design-hub-review/scripts/audit_html.py <file.html> --tokens design-hub/tokens.json --base 4 --format md
   ```
   (`--base` is the spacing grid unit, default from the token `spacing.base` if present. `--format json` is available.) It reports hard-coded colors (with the matching token when one exists), off-grid spacing, off-scale font sizes, low contrast pairs, and structural accessibility problems.
3. **Judgment pass against `rules.md`** for what the script cannot see: component usage and states, hierarchy and consistency, naming, content rules, and anything the rules state that is not a number. Read `references/review-checklist.md` for prompts. Cite the exact rule for every finding ("rules.md > Components: every interactive component has a focus state").
4. **Write the report**, ordered by severity:
   - **Blocker**: breaks accessibility, contrast, or a hard rule
   - **Major**: off-system values or missing states that cause visible inconsistency
   - **Minor**: polish, naming, Figma-readiness
   For each: where it is (selector/line/element), what rule it breaks, the fix (the token or value to use). End with a pass/fail summary and counts per severity.
5. **Offer to fix**, and when the user agrees, edit the same HTML file and re-run the audit to confirm the findings are gone. Report the before/after counts.

## Principles

- Don't flag what the system allows. If a value matches a token, the finding is "use `var(--x)`", not "wrong value".
- One underlying problem is one finding, with its occurrence count, not twenty lines.
- If a rule seems wrong or the system lacks a token the design clearly needs, report it as a system gap for the Design Hub owners, separate from design defects.
- For a Figma design, use the Figma connector (see design-hub-figma-sync) to read frames and apply the same checklist to its variable bindings, text styles and layer names.
