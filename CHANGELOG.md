# Changelog

## Unreleased

- **New: three skills for product design.** Until now the design track checked that a design was complete and on-system, not that it was good.
  - `aidlc-visual-direction` (`/aidlc-direction`), for a project with no design system: two or three looks derived from the product's subject, each on the same real screen; `direction_check.py` checks the contrast of every colour pair in every theme; a person chooses, and the choice becomes `design-hub/`. `--tokens` runs the colour check on any token file.
  - `aidlc-design-critique` (`/aidlc-critique`): `aidlc-design-critic-agent` has a third mode, `screens`. It walks the key journeys on the rendered screens and ranks at most twelve findings (`DC-n`), marked measured, seen or opinion; the Designer decides on each. G2 warns when a UI has no critique and fails on a serious finding left open.
  - `aidlc-ui-quality` (`/aidlc-ui-review`): `ui_check.py` reports missing names, labels, focus and more by file and line, only on lines the change added; then the running app by keyboard, widths and zoom. G3 shows its findings as a warning when a change touches a UI file.
  - Screen specs now say what each action shows at once, on success, on failure, and how to undo it (`interaction-patterns.md`).
- **New: see every decision that waits for a person.** `aidlc_gate.py all --root NNN` puts a feature's open gates up to G4 on one page, with only what needs attention; a fast-lane page counts as one decision. `aidlc_status.py --worktrees` lists the features of every git worktree. A finished draft now points to its gate, not back to the skill that wrote it.
- **New: `aidlc_gate.py merge` lists what a branch still lacks**: gates, test results, readiness report, design review. The CI workflow prints it on each pull request; it informs and does not block (`--strict` does). New installs get the step; add it to an existing `aidlc.yml` by hand.
- **New: features built before Spec Freeze are reported (R1)** by the status, the gate packs, the metrics and the audit.
- **Changed: "do it all" in plain words is a run.** "Act as every role until it's done" follows `/aidlc-run` and stops at G1 and G2, and each step loads its skill.
- **Fixed: a test proves only its own feature.** Criterion IDs repeat across features, so a test of another feature could count as proof. Name the feature in the test (`003/US-001.2`); a test that names none still counts, with a warning.
- **Fixed: feature and ADR numbers are free in every worktree and branch**, not only in this checkout. `aidlc_config.py next` prints them, with a free service port.
- **Fixed: the audit** counts a forked session once, reads the sessions and specs of every worktree, lists spec work done without a skill, and estimates the cost of sessions that have no cost record yet.
- **Fixed: gate evidence.** G2 lists only the proposed ADRs the feature cites, G3 reads every folder in `--tests`, and G4 warns when results come from another build. A readiness report shows as validated only when its `Status:` says so.
- **Changed: `tc_check.py`, `tasks_check.py` and `design_trace.py` take `--root NNN`**, like the other checkers.
- **New: install without a clone.** `install.py` works on its own: it downloads the package from GitHub (with `gh`, a token, or no sign-in for a public repository), runs that version's installer and cleans up. `--ref` chooses a branch, tag or commit; `status` says where the installed version came from. It now stops before writing anything when Python is older than 3.11.
- **New: the fast lane.** `/aidlc-fast` takes one small, Tier 1-2 change from intent to G3 on a single page, `change.md`: one approval covers G1 and G2, then tests, code and pre-review run without a stop. The approval carries the page's fingerprint, so an edit voids it, and G3 fails when the diff leaves the page or touches Tier 3. It replaces the old small-change lane, which skipped G2 and then failed G3 for the lack of it. A one-story change on Tier 3 files is a feature.
- **Fixed: tests are found in more stacks by default.** `[develop.levels]` now knows the usual Python, Go, Rust, JVM and JavaScript test files, so `test_first.py` works there without configuration.
- **New: `/aidlc-run` goes to the next gate.** It does every Analyze or Ideate step up to G1 or G2 and asks in rounds: two before G1 (questions, review), one before G2 (decisions). `aidlc_run.py` plans it from the feature's files, so it resumes after `/clear`, and logs each round in `run.md`; `aidlc_metrics.py` shows the rounds and the hours waited. Gates, choices and accepted risks still need a person's words. `/aidlc-next` is unchanged.
- **Repository and database knowledge.** `/aidlc-repo-knowledge` turns any repository, and optionally its databases, into a knowledge hub for every role.
  - `aidlc-repo-knowledge`: `repo_scan.py` reads any stack (languages, frameworks, components, HTTP routes, screens, entities and tables, value sets, messaging, environment variable names, infrastructure, CI, tests). `db_schema.py` snapshots PostgreSQL, MySQL, SQLite or a schema dump from catalog queries in a read-only session, never rows. `repo_pages.py` renders both as the `generic` knowledge profile (`kb_generic.py`), so `kb_build.py check` keeps the pages true in CI.
  - `aidlc-business-knowledge`: `biz_mine.py` mines business evidence (lifecycles, limits, validations, refusals, roles, schedules, test titles, database comments). The AI writes plain-language product pages in which every rule cites `path:line` and a confidence level; `biz_check.py` verifies the evidence, IDs, drafts and coverage, and lists the questions for the Product Owner.
- **New: G3 reads the approval from the GitHub pull request.** With `[review] source = "pull_request"`, `pr_review_check.py` passes only when a person with write access, who neither opened the pull request nor wrote a commit in it, approved the code as it is now. New installs with a GitHub remote start with it; set `record` when you work alone. Existing projects keep `record` until they set it, and `/aidlc-adopt` asks.
- **Fixed: self-review.** A commit that changes code and names no model now counts as written by hand, so its author cannot sign the review record. Before, only `Model: none` did.
- **New: the guard hook.** `.claude/hooks/aidlc_guard.py` refuses an agent's pushes, version tags and pull request merges or approvals, and asks the person before a gate-log edit (showing the row) or a merge into the default branch. Sub-agents are refused both. `install` and the first `upgrade` add one entry to `.claude/settings.json` and keep the rest; `--no-guard` leaves it out; `[guard]` in `aidlc/config.toml` tunes it; the doctor and `install.py status` report whether it is on.
- **Fixed: the mutation gate no longer passes in silence on other stacks.** A critical module is now a Tier 3 source file in any language, not only `.ts`/`.tsx` under `src/`. One that no tool covers fails G3 and G4 until `[develop] mutation_command` is set or the approver accepts it by name. Tier 3 files that are not program source, migrations and infrastructure are listed as not mutated.
- **Fixed: G4 can pass on a fresh install.** The installer writes `[commands] baseline`, `/aidlc-adopt` asks for it, and without it `assurance_run.py` joins lint, typecheck, test and build.
- **Fixed: the CI workflow no longer fails on a new Python project.** `instruction_check.py` accepts the flags of the project's own `[commands]`.
- **Fixed: `/aidlc` exists.** The status command was documented but not shipped. The doctor now fails when a doc names an `/aidlc...` command that is not installed.
- **Fixed: `/aidlc-adopt` reports empty Forbidden and Mandated sections as to do.**
- **Changed: no more leftovers of the first product** in commands, checklists and templates (`./init.sh`, `pnpm start`). Ticket data classes are `platform-read`/`platform-write` and `cloud-read`/`cloud-write`; the old `cluster-*` and `gcp-*` names are still read.
- `kb_build.py` skips a page a profile returns `None` for.

## 0.1.0 (2026-12-19)

The first package of the AI-DLC framework. It is product-neutral: this repository is the source.

- **Installer.** `install.py` installs the framework into any git project and offers `install`, `upgrade`, `status`, `uninstall` and `list`. A checksum manifest lets an upgrade replace only the files you did not edit; edited files get a `.new` copy instead.
- **Project scaffold.** Project files are generated from what the installer finds in the project: the stack and commands, the default branch, and the risk tiers.
- **Optional CI workflow.** `--ci` adds a CI workflow and a pull request template.
- **`aidlc-adopt` skill.** It lists what the project still has to tell the framework and fills each item in with the owner.
- **Config-driven checkers.** The smoke test, docs-drift check, log scan, pipeline check and others read optional `aidlc/config.toml` tables and print `skipped: <why>` when unset.
- **Profiles.** `profiles/<name>/` overlays files on the core, with an optional `config.append.toml`. None ships yet.
