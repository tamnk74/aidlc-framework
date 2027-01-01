# Changelog

## Unreleased

- **New: turn strict mode on or off with a command.** `/aidlc-strict on|off` (`aidlc_config.py strict on|off`) sets `[gates] strict` and
  says when another setting keeps it on. The guard asks the person before it is turned off.
- **Changed: the PRD template has more sections**: team and sign-off, scenarios and a key persona, a release table, go-to-market, designs,
  and questions with their answers.
- **New: in solo mode the agent can merge its own work.** With `[guard] agent_merge = true` in `aidlc/config.local.toml`, the guard lets the
  main session merge a work branch into the default branch once the new `verify_merge.py` has passed on that commit. Off by default; strict
  and team mode switch it off; pushing the default branch stays refused. Projects installed before add the words in `CLAUDE.md` with
  `install upgrade`.
- **Changed: a commit made ahead of G2 can be kept on a work branch.** With a `Built-ahead:` line, the commit check takes it even in team or
  strict mode. `lane_check.py` and the merge still need the gate.
- **Fixed: the size check counted the `.new` files an upgrade leaves.**
- **Fixed: an open question counted as closed when its text only mentioned a word like "accepted" or "deferred".**
- **Fixed: `spec_check.py` failed a unit that changes a file another unit creates.**
- **Fixed: tests under `test/` in JavaScript and TypeScript projects were not found** by `test_first.py`.
- **Fixed: `install` took a work branch for the default branch** in a clone without `main` or `master`.
- **New: planning rounds.** `/aidlc-planning` takes several initiatives through five steps with deadlines before a quarter is planned: draft PRD,
  technical assessment (`/aidlc-assess`), business alignment (`/aidlc-align`), capacity check (`/aidlc-capacity`) and readiness review
  (`/aidlc-planning-review`). `planning_check.py` checks the documents, adds up each team's capacity and fails an overbooked one; `status`
  shows the open round and what is late. No gate changes. The PRD template has four new sections and a `Reviewed with:` line, which only an
  initiative in a round needs: PRDs you already have still pass.
- **Fixed: `/aidlc-new` told to build without stopping now points to "Building ahead".**
- **Fixed: a commit of records alone failed `batch_check.py`** for naming no task. It no longer needs one.
- **Fixed: a change to `.gitignore` was counted as product code**, so the installer's own commit was in no lane.
- **Fixed: a Bun project without `bun.lockb` was set up with `npm`.** `install` now reads `bun.lock`, and, with no lockfile, a script that
  starts `bun`. A project installed before changes `[commands]` in `aidlc/config.toml` by hand.
- **New: let the agent push its branches.** `[guard] agent_push = true` in your own `aidlc/config.local.toml` lets the main session push
  work branches such as `feature/`, `bugfix/` and `hotfix/`. The default branch, `develop`, `release/`, force pushes, deletes, tags and
  pull request merges are refused as before, and strict and team mode switch it off. The guard now asks before an agent edits that
  file.
- **New: solo and team mode.** `[project] mode = "team"` turns strict mode on and reads G3 from the GitHub pull request
  review. `solo`, the default, leaves your settings as written, so nothing changes for a project without the key.
  `install --mode solo|team` writes it; `--mode solo` also sets `[review] source = "record"`. To switch an installed
  project, add the key under `[project]` on the default branch: `upgrade` does not edit `config.toml`.
- **New:** "Try it early": the first bolt of anything a person uses is a thin path they can run, handed to them before its
  full test round and review. Each task still starts with a failing test, and no gate changes.
- **New:** a limit on agents that build, test or run models: one per 4 cores and 8 GB of memory, and more than one only
  while the computer's load is below its core count.
- **New:** `status` and the doctor warn when the default branch or another worktree has a newer framework version than
  the branch you are on. An upgrade reaches only the branch it is committed to; merge it into this one.
- **Fixed: the audit missed sessions kept under `CLAUDE_CONFIG_DIR`.** It reads that folder and `~/.claude`.
- **Fixed: a build after a status call was billed to the status skill.** The status run now ends when building starts.

## 0.3.0 (2026-12-27)

**After you upgrade**

`upgrade` replaces the framework's files and does not change the rest of your project. No template or profile changed since 0.2.0. If your project
keeps copies of the skills and agents (`mirror_dirs`), run `aidlc_doctor.py --sync-mirror` afterwards: the doctor fails until the copies match.

**If you edited framework scripts, merge every `.new` file before you trust a report.** Old and new scripts run together until then. In one project,
`status` showed every approved gate as `none` until `aidlc_specs.py` was merged.

What can now fail or be refused, in a project that passed on 0.2.0:

- `tier_check.py`, `mutation_check.py --verify`, `diff_guard.py` and the release checks fail when they find nothing to check. Name the task in every
  commit with product code (`Task: NNN/T-nnn`), or pass the `--base` the work started from.
- `release_manifest.py check`, `migration_check.py` and `rollback_rehearse.py` fail on an empty release.
- The G3 pack compares with the default branch, so the diff guard now reads committed work and can report what it never saw.
- G2 runs design traceability again instead of reading the saved report, so it fails where the design has moved on since. A feature built with no
  HTML designs passes it with the line `No HTML designs: <why>` in its design brief.
- `install` writes nothing when it cannot read the releases. With no network, use `--local` in a clone.

- **Changed: `install` installs the latest release too.** Without `--ref` it installed `main` when downloaded, and whatever was checked out from a
  clone, so a new project could start ahead of the latest release and `upgrade` then refused to touch it. It follows the same rules as `upgrade`,
  below. **`--local`** installs a clone's own files, as before; you need it with no network, or for a profile kept in a clone.
- **Changed: `upgrade` installs the latest release.** Without `--ref` it installed `main` when downloaded, and whatever was checked out from a
  clone, released or not. It now installs the highest `vX.Y.Z` tag in both cases.
  - To install a clone's own files, as before, add **`--local`**. A project with a profile kept in a clone needs it.
  - It changes nothing when the releases cannot be read, or when the project has a newer version than the latest release.
  - A clone of a fork takes the releases of `AIDLC_REPO`, which defaults to this repository.
- **Fixed: an upgrade from a package without the project's profile removed the profile's files.** It now stops and changes nothing.
- **Fixed: `status` compares with the latest release.** It compared with whatever package it ran from, which without `--ref` was `main`, so a
  project on a release was told to upgrade to unreleased work. It now reads the highest `vX.Y.Z` tag from GitHub and names the command,
  `upgrade --ref vX.Y.Z`. It needs no download, and says so when it cannot read the releases. With `--ref`, or with `AIDLC_ARCHIVE`, it
  compares with that package, as before.
- **Fixed: checks that passed on nothing.** Once a ticket was merged, its branch differed from `main` in nothing, so `tier_check.py`,
  `mutation_check.py --verify`, `diff_guard.py` and the release checks compared nothing and passed.
  - A ticket's change is now found by the commits that name it (`Task: NNN/T-nnn`), on a branch that holds several tickets and after the merge.
    When no commit names it, the check fails and says so.
  - A release that is already merged is compared with the tag before it, or with the commit that brought the framework in. An empty release fails
    `release_manifest.py check`, `migration_check.py` and `rollback_rehearse.py`.
  - `--base main` uses `origin/main` when there is no local branch, and stops when there is neither.
  - The G3 pack compares with the default branch without being told to. Before, the diff guard read only uncommitted work.
- **Changed: a feature branch may hold several tickets.** `batch_check.py` failed each ticket for the commits of the others, and held the whole branch
  against one ticket's size cap. It now counts the ticket's own commits and lists the other tickets as a warning. A commit that names no task still fails.
- **New: G3 for a whole feature.** `aidlc_gate.py G3 --root NNN` without a ticket checks every finished task that no G3 row names, one row per check, and
  finds the test folders itself. The gate and the feature may stand in either order: `aidlc_gate.py G4 001`.
- **New: ten situations that are often missed.** `often-missed.md` lists what reviewers and owners found in real products and the tests did not:
  leaving while something is saved, cancelling at a bad moment, lost keyboard focus, small windows, a screen that promises something else. Test cases have a
  table for them, `tc_check.py` warns about a situation with neither a case nor a reason, and the reviewer tries them in the running product.
- **New: how to build ahead of the approvals.** The orchestrator and the runbook say what to keep when a person asks for everything at once, and the
  build ends with `handover.md`: how to start it, what to try, what was decided for the owner, what is known to be wrong, which gates wait.
- **Changed: the reviewer and the independent QA check compare each test with its test case**, step by step, and name what the test does not prove.
- **Fixed: the commit message template** ended with `Refs: T-003`, which puts a commit in no lane. It now ends with `Task: NNN/T-003` and the model.
- **Fixed: false failures.** "Marked create, but it already exists" for a file the feature itself built, also without a G2. `ui_check.py` on headings that only a
  script focuses. `doc_drift.py` on an option that any program in the repository parses. A missing sibling test fails a spec only on Tier 3 or under
  `[debt] sibling_test_roots`; elsewhere it is a warning.
- **Fixed: the next step.** `aidlc_status.py` no longer asks for a decision record that no decision needs or after G2, and names one page with every open gate
  for a feature that is built with no gate. A task marked `doing` counts as in progress everywhere, and `operations/runbook-*.md` counts as a runbook.
- **Changed: design traceability is checked live at G2**, not read from an old file. A line `No HTML designs: <why>` in the design brief lets screen
  specs suffice, for the design lead to accept.
- **Changed: smaller reports.** `openapi_check.py` asks a unit only for its own stories, `debt_scan.py` lists a module once, and `delivery_metrics.py` says when
  there was no deploy to measure. The installer says to start Claude Code in the project's folder, and to keep formatters out of `.claude/`.
- **New: the runbook page "How the phases connect"**: the chain of files and who owns each, what the receiver checks at each seam, and how work goes back.
- **New: a principles page.** `principles.md` explains the five core principles of the approach (iterative, composable, context-aware, AI-augmented, non-linear) and the rulebook's six working principles, with how each is held and broken. `theory.md` now compares the way of working with a traditional SDLC or Agile.
- **New: a maturity model and a capability matrix.** `maturity.md` gives five levels, from ad-hoc to optimized, on four dimensions, with the evidence for each line and how to move up. `capabilities.md` sets twelve capability domains against the five phases, names the skill that covers each cell and marks what stays yours. Both are pages of the runbook, and the doctor checks the skill and script names they cite.

## 0.2.0 (2026-12-27)

**After you upgrade**

`upgrade` replaces the framework's files and its managed block in `CLAUDE.md`, and the first one adds the guard hook. It does not change the
rest of your project. If your project keeps copies of the skills and agents (`mirror_dirs`), run `aidlc_doctor.py --sync-mirror` afterwards: the
doctor fails until the copies match.

What can now fail or be refused, in a project that passed on 0.1.0:

- `tc_check.py`, `release_gate.py` and `ac_test_coverage.py` fail when they can read no acceptance criterion.
- G2 fails a feature with no stories, and G4 a readiness report that does not exist.
- A changed Tier 3 source file that no mutation tool covers fails G3 and G4, until `[develop] mutation_command` is set or the approver accepts
  it by name.
- `batch_check.py` refuses a task that does not exist or is already done. `release_gate.py` and `predeploy_check.py` refuse an unknown feature.
- A commit that names no model counts as written by hand, so its author cannot sign the review record.
- The doctor fails when a document names an `/aidlc...` command that is not installed.
- The guard refuses an agent's pushes, version tags and pull request merges. `--no-guard` leaves it out.

What to add by hand, if you want it:

- In your CI workflow: the step "What this change still lacks before it merges" from `templates/ci/aidlc.yml`.
- In `aidlc/config.toml`: `[commands] baseline`, `[gates] strict` (off by default) and `[review] source = "pull_request"` (needs `gh`; without it
  G3 keeps the signed review record).
- `docs/aidlc/policy.md`: copy `templates/policy.md` and decide its lines. Until then the defaults hold.

- **New: a blueprint for building the framework.** `BLUEPRINT.md` sets out what to build, which formats to fix first, the order to build in and
  how to know each step is done, for someone who has not worked on it. It is not installed, so projects see no change.
- **New: a Node.js version of the framework, for projects without Python.** `install.mjs` installs it, on Node.js 22.13 or newer and with no
  packages: the same skills, commands and gates, with every checker, the guard and the commit check as `.mjs` scripts, and the texts naming
  those. `install.py` goes on installing the Python scripts.
  - **Switch a project:** `upgrade --runtime node`, and back with `--runtime python`. Your own changes to the settings entry stay, and a
    script you edited is kept beside the new ones. Without `--runtime`, an upgrade keeps what the project has. Afterwards, run `kb_build`
    with `build` once, because the generated knowledge pages name their script, and change the files of yours that the output lists.
  - **OpenAPI files in YAML** need no extra package there: the scripts read the common part of YAML themselves, and stop at the rest.
  - A knowledge profile of your own (`kb_<name>.py`) has to be written again as `kb_<name>.mjs`.
- **New: break down a complex technical task.** `aidlc-task-breakdown` slices stories. Nothing said how to split work whose difficulty is in how
  its parts depend on each other, the Spike lane had no skill, and nothing put a big change in an order that keeps the system working.
  `/aidlc-breakdown` runs three new skills and then the task breakdown, and says so when the work is simple enough to skip them.
  - `aidlc-technical-breakdown`: components (`CMP-n`) with one owner per piece of data, and a seam (`SEAM-n`) with a contract, a failure
    behaviour and a proof for every dependency. `cochange.py` lists files that keep changing together, which imports do not show.
  - `aidlc-spike` (`/aidlc-spike`): one question (`SPK-n`) with its pass mark and time box written first, a throwaway experiment, the
    evidence, and what the answer changes. It is also the Spike lane's skill, and `/aidlc` now shows a spike in its own
    folder as done once it is answered, instead of asking for its requirements for ever.
  - `aidlc-build-sequence`: steps (`STEP-n`) that each merge, leave the system working, can be checked and can be undone; one-way steps apart.
  - `breakdown_check.py` and `spike_check.py` run in the G2 pack when `construction/breakdown.md` or `spikes.md` exists. Nothing changes for a feature
    without them.

What two real projects showed when read a second time: 41 of 41 commits on one branch in no lane, and twenty features built and on main while the status said "not started".

- **New: a product level for the Product Owner, above the features.** Four skills write in `aidlc/product/`: `aidlc-market-research` (every finding has a source and a basis), `aidlc-product-requirements` (the PRD), `aidlc-epic-breakdown` (epics and user stories from a PRD or any complex request) and `aidlc-roadmap-priorities` (one ranked list, with a reason where it departs from the score). Commands: `/aidlc-product`, `/aidlc-market`, `/aidlc-prd`, `/aidlc-epics`, `/aidlc-roadmap`. `product_check.py` checks all four documents. They open no gate: `/aidlc-new <initiative>/EP-n` starts a feature from an epic, and the status lists each initiative with its next step.
- **New: the theory, the policy and the rules in detail.** Three pages beside the rulebook: `theory.md` (why it works this way), `policy.md` (who is accountable, what an agent may do, which data it may see, how an exception is made) and `rules.md` (R1-R12 one by one: the reason, how strongly each is held, how it gets broken, its exceptions). The runbook's pages are made from them, and the doctor fails when `rules.md` words a rule differently from `framework.md`.
- **New: `docs/aidlc/policy.md`**, the ten decisions about AI that a project makes for itself, each with a default. New installs get it, and `/aidlc-adopt` lists the lines nobody has decided. An existing project writes it from section 13 of `policy.md`, or copies `templates/policy.md`; until then the defaults hold.
- **New: strict mode.** `[gates] strict = true` in `aidlc/config.toml` accepts no gate approved in advance ("by standing delegation") and fails `aidlc_gate.py merge` when product code lacks a gate; the doctor and the commit check then refuse code in no lane. It is off by default, and off nothing changes. The strictest of the branch and the default branch counts. `aidlc_config.py strict` says whether it is on. To turn it on in an installed project, add the `[gates]` table by hand on the default branch, and make the CI check required in branch protection.
- **New: the status knows what is built.** A feature whose code is in the commits but has no G2 or G3 shows as `Built / a person reviews what was built`, not as "write the requirements". A released feature shows `done`; a document skipped on the way is listed under "Approved without". The overview names tasks still `todo` that a commit names.
- **New: `lane_check.py --merged`** checks the default branch's own history, which the branch check never sees again. Commits in no lane fail; commits that name a task already done are listed to look at. `[develop] lane_since` starts the count later. The merge page lists a branch's commits in no lane.
- **New: G1 reads out the assumptions nobody confirmed**, and a pack run with `--allow-open-tasks` says so.
- **Changed: one reader for stories, criteria, test cases and requirements.** Criteria with their own id (`1. US-001.1 Given ...`), a `Proves` column, and requirements in a list under `## Functional` are read by every checker. A story with no priority counts as Must.
- **Changed: `tc_check.py` and `release_gate.py` fail when no criterion can be read.** They passed on nothing. The doctor names what cannot be read. A project that passed before may now fail: its criteria were never checked.
- **Fixed: a ticket no longer fails once its `create` file is built**, as with specs.
- **Fixed: `ac_test_coverage.py` reads stories through the shared reader, and fails when it can read no criterion.** It had its own parser and reported `Covered 0/0`, exit 0.
- `batch_check.py` warns when the branch is behind its base; `assurance_run.py` writes each step's output to `assurance-<step>.log` as it runs; the task table has a `Status` column; code review scans the branch's commits for secrets, not only the final diff.
- **Fixed: `release_gate.py` and `predeploy_check.py` take `--root NNN`** and refuse an unknown feature. They read it as an empty one.
- **Fixed: `upgrade` says which version it came from.** After a real upgrade it printed the new version twice.
- **Fixed: the installer ships no `.pyc` files**, and an upgrade says when `.new` files leave a mix of versions.
- The doctor reports documents left in Draft on one line per gate. `batch_check.py` suggests the base of a stacked branch.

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
What the first real product built with the framework showed: 27 commits with product code went into no lane while the doctor said PASS.

- **New: `lane_check.py`** lists the commits with product code that name no approved, open work. The status and the doctor show its summary; `[develop] lane` makes it a warning or an error. `batch_check.py` refuses a task that does not exist or was already done.
- **New: the commit check.** `install.py install|upgrade --commit-hook` adds a git `commit-msg` hook that asks the same at each commit, also for a session started in another folder, which never loads this project's instructions or guard. It leaves your own hooks alone and never blocks a commit because Python is missing.
- **Changed: a request in plain words is intake.** The managed block in `CLAUDE.md` now says it, says how to handle a list of features, and says what "don't ask me" does not change. Gates approved by delegation are shown as read by nobody.
- **Fixed: a table row the reader did not know hid the rest of the table.** A `Dockerfile` row in a plan became the header of the rows below it, which gave false failures ("not in the plan", "no tier", "action ''"). Files without an extension are now files.
- **Fixed: checks that passed on nothing.** G2 passed the trace check with no stories at all; G4 passed a readiness report that did not exist; a spec with screens and no design counted as "no UI". The G3 pack no longer says "Ready to present" with rows left for a person.
- **Fixed: a spec no longer fails once it is built.** A file marked `create` that this feature's own commit added since the unit's G2 is the spec coming true.
- **Fixed: a red run that never reached the tests is named as such.** `Cannot find module` makes any test red and proves nothing.
- **Fixed: done is not reviewed.** With every task done and no G3 recorded, the next step is G3, not Launch.
- **Fixed: releases mix up features no more.** `007/T-002` is not read as this feature's `T-002`, in the manifest and the migration check. Work of another feature in the release range must exist and have its own G3.
- **Fixed: the audit saw no runs** when the model opened a skill's file or ran its script instead of calling it, counted forked sessions more than once, and showed unknown cost as $0.00. It now reads the repository's other worktrees, and `--transcripts` can be repeated.
- **Fixed: the mutation gate** fails on a `--tests` file that did not run; its `--help` no longer crashes.
- **Fixed: `new-feature`** takes a number that is free on every branch and worktree.
- **New: `tests/run_all.py`** runs every suite in an installed copy, several tests at a time.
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
