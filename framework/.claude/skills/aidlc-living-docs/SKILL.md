---
name: aidlc-living-docs
description: Operations and Developer skill, AI-DLC Phase 5 (Curate). Keep the docs describing the product that exists. It checks README.md, docs/ and the runbook against the code: every option in the configured usage file is documented, and every flag, package script, route and environment variable a doc names still exists. A user-visible change since a base (a new option, view or route, or a changed guard) without a README change fails. Then the stale text gets updated, and a person checks it. Use whenever the user asks to update the docs, whether the README is current, after a release or an incident that changed a runbook, docs drift, living documentation, or "is this documented?", even if they only say "check the docs".
---

# AI-DLC living documentation

`README.md` is the product's contract with its user: when behaviour and README disagree, that is a bug. Docs rot quietly. An option gets added, a route gets renamed, or a runbook names a script that went away, and nobody notices until someone follows the doc at the wrong moment. This skill finds the rot from the code side, so the fix is a short, specific list rather than a reread.

## 1. Find the drift

```bash
python3 .claude/skills/aidlc-living-docs/scripts/doc_drift.py              # the docs against today's code
python3 .claude/skills/aidlc-living-docs/scripts/doc_drift.py --base main  # also: user-visible changes on this branch without a README change
```

It checks these in `README.md`, `docs/**/*.md` and the runbook's pages:

- every option in the configured `usage_file` appears in the README;
- every `--flag` the README names is accepted. Lines about `docker`, `git` and other tools describe those tools and are skipped;
- every package-manager script a doc names exists; for the runbook, in either `package.json`;
- every path under the configured `route_prefix` matches a route literal in the configured `route_files`;
- every environment variable with the configured `env_prefix` is read somewhere.

The product-specific checks (usage file, route files, env prefix, guard files, view glob) are set in the optional `[docs]` table of `aidlc/config.toml`; one that is not configured prints "skipped: not configured" instead of passing silently.

With `--base`, the following changes FAIL when the README did not change:

- a new or removed option;
- a new `*View.tsx`;
- a new route;
- a change to a guard (the files `[docs]` in `aidlc/config.toml` names).

Other UI changes only WARN.

The knowledge hub's `generated/` pages are checked by `kb_build.py check`. The instruction file is checked by `aidlc-instruction-review`.

## 2. Update what is stale

For each finding, update the doc, not the code, unless the code is what is wrong. Before writing, read the code that is the truth: USAGE, the route's handler, the guard. Keep the README's style:

- one row per view or action in its tables;
- what it shows, what it changes, and what protects it (read-only mode, write mode, deletion opt-ins, production warning, confirmation step: whatever the project's safety rules define);
- plain, specific English.

After an incident, also update:

- the **runbook** entry for the symptom (`aidlc-incident-response`, `runbooks.md`): what the alert or log looks like, the first check, the mitigation, and who decides;
- **operate pages** in `runbook/` when a procedure changed;
- the **knowledge hub**: `python3 .claude/skills/aidlc-knowledge-hub/scripts/kb_build.py build` after code changes that touch routes, flags, views or error codes.

## 3. A person checks it

Docs are checked by a human before they merge, like code. Show the diff and say what each change is based on (file:line in the code). The README's first paragraph is the safety contract: a change to it is Tier 3 (threat model, line-by-line review).

## Rules

- Never document behaviour you did not read in the code or see in the running app. If you are unsure, ask or verify with the project's run command on a free port. Never touch the user's own running instances.
- Never put real cluster names, project IDs, tokens or Secret values in docs or examples.
