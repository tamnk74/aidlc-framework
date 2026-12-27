---
title: Upgrade, status and uninstall
description: Keep the framework current without losing your edits, see what you changed, and take it out again.
---

## Upgrade

Without a clone, use the [one-line command](/aidlc-framework/install/from-github/#upgrade-status-and-uninstall). From a clone:

```sh
cd ~/aidlc-framework && git pull                   # for the newest installer
python3 install.py upgrade <project> --dry-run     # see what would change
python3 install.py upgrade <project>
python3 install.py status  <project>
```

`upgrade` installs the latest release, which is the highest `vX.Y.Z` tag on GitHub, whether you run a clone or the downloaded
installer. `--ref` picks another branch, tag or commit. `--local` installs the files of your clone as they are, to try a change
before it is released. It changes nothing when the releases cannot be read, or when the project has a newer version than the
latest release.

`upgrade [--dry-run] [--profile NAME] [--restore] [--local]` compares every framework file with the checksum the manifest
recorded at install, and decides file by file:

| The file is | `upgrade` does |
|---|---|
| Not edited by you | Replaces it with the new version |
| Edited by you, and the package changed it | Keeps yours and writes the new version next to it as `<file>.new` |
| Edited by you, and the package has not changed it | Keeps yours |
| Deleted by you | Leaves it deleted; `--restore` brings it back |
| No longer shipped by the package | Removes it, unless you edited it |
| A file of yours at a path the package starts shipping | Keeps yours; ours goes to `.new` |

Each package change is offered once as a `.new` file: merge it into yours, then delete the `.new` file. The
managed block in `.claude/CLAUDE.md` is refreshed on every upgrade. `--dry-run` writes nothing. `--profile`
switches profile during an upgrade. After a real upgrade the same two checks as at install run again.

The first upgrade that brings the [guard](/aidlc-framework/operate/guard/) adds its entry to `.claude/settings.json`. If you take
the entry out later, upgrades leave it out; `--restore` puts it back.

Project files (`aidlc/config.toml`, specs, the knowledge hub, the records) are never touched by an upgrade.

## Status

```sh
python3 install.py status <project>
```

Prints the installed version against the latest release, and lists the files you edited, the files that are
missing and the `.new` files still to merge. The latest release is the highest `vX.Y.Z` tag on GitHub; when you are behind it, `status`
names the command, `upgrade --ref vX.Y.Z`. To compare with one version instead, add `--ref`.

## Uninstall

```sh
python3 install.py uninstall <project> [--keep-modified]
```

Removes every framework file, their `.new` copies and bytecode caches, the managed block in `.claude/CLAUDE.md`,
the guard's entry in `.claude/settings.json`, and the manifest. With `--keep-modified`, files you edited are kept. Your project files and specs stay; delete
them by hand if you want no trace.

## List

```sh
python3 install.py list
```

Prints the package version and each available profile with its file count.
