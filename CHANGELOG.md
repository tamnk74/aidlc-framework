# Changelog

## 0.1.0 (2026-12-19)

The first package of the AI-DLC framework. It grew in the Kestrel project and is now generic: this repository is the source, and Kestrel's own checks are the `kestrel` profile.

- **Installer.** `install.py` installs the framework into any git project and offers `install`, `upgrade`, `status`, `uninstall` and `list`. A checksum manifest lets an upgrade replace only the files you did not edit; edited files get a `.new` copy instead.
- **Project scaffold.** Project files are generated from what the installer finds in the project: the stack and commands, the default branch, and the risk tiers.
- **Optional CI workflow.** `--ci` adds a CI workflow and a pull request template.
- **`aidlc-adopt` skill.** It lists what the project still has to tell the framework and fills each item in with the owner.
- **Config-driven checkers.** The smoke test, docs-drift check, log scan, pipeline check and others read optional `aidlc/config.toml` tables and print `skipped: <why>` when unset.
- **Profiles.** `generic` is the core. `kestrel` adds Kestrel's own checks.
