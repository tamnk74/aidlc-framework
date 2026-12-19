# Changelog

## 0.1.0 (2026-12-19)

The first package of the AI-DLC framework, built from Kestrel at commit `cb3de8d`.

- **Installer.** `install.py` installs the framework into any git project and offers `install`, `upgrade`, `status`, `uninstall` and `list`. A checksum manifest lets an upgrade replace only the files you did not edit; edited files get a `.new` copy instead.
- **Project scaffold.** Project files are generated from what the installer finds in the project: the stack and commands, the default branch, and the risk tiers.
- **Optional CI workflow.** `--ci` adds a CI workflow and a pull request template.
- **`aidlc-adopt` skill.** It retargets the framework's Kestrel examples to the host project, and you approve each file.
- **Profiles.** `generic` is the core. `kestrel` adds `kestrel-verify`.
