# Changelog

## Unreleased

- **Repository and database knowledge.** `/aidlc-repo-knowledge` turns any repository, and optionally its databases, into a knowledge hub for every role.
  - `aidlc-repo-knowledge`: `repo_scan.py` reads any stack (languages, frameworks, components, HTTP routes, screens, entities and tables, value sets, messaging, environment variable names, infrastructure, CI, tests). `db_schema.py` snapshots PostgreSQL, MySQL, SQLite or a schema dump from catalog queries in a read-only session, never rows. `repo_pages.py` renders both as the `generic` knowledge profile (`kb_generic.py`), so `kb_build.py check` keeps the pages true in CI.
  - `aidlc-business-knowledge`: `biz_mine.py` mines business evidence (lifecycles, limits, validations, refusals, roles, schedules, test titles, database comments). The AI writes plain-language product pages in which every rule cites `path:line` and a confidence level; `biz_check.py` verifies the evidence, IDs, drafts and coverage, and lists the questions for the Product Owner.
- `kb_build.py` skips a page a profile returns `None` for.

## 0.1.0 (2026-12-19)

The first package of the AI-DLC framework. It is product-neutral: this repository is the source.

- **Installer.** `install.py` installs the framework into any git project and offers `install`, `upgrade`, `status`, `uninstall` and `list`. A checksum manifest lets an upgrade replace only the files you did not edit; edited files get a `.new` copy instead.
- **Project scaffold.** Project files are generated from what the installer finds in the project: the stack and commands, the default branch, and the risk tiers.
- **Optional CI workflow.** `--ci` adds a CI workflow and a pull request template.
- **`aidlc-adopt` skill.** It lists what the project still has to tell the framework and fills each item in with the owner.
- **Config-driven checkers.** The smoke test, docs-drift check, log scan, pipeline check and others read optional `aidlc/config.toml` tables and print `skipped: <why>` when unset.
- **Profiles.** `profiles/<name>/` overlays files on the core, with an optional `config.append.toml`. None ships yet.
