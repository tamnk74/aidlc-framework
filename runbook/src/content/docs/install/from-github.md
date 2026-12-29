---
title: Install from GitHub
description: Install, upgrade and remove the framework with one command, without cloning its repository.
---

You do not need a clone. The installer is one file: run it, and it downloads the rest to a temporary folder, installs it into your project
and deletes the folder.

## Before you start

- **Python 3.11 or newer.** Check with `python3 --version`. The Python that comes with macOS is older: use `python3.12`, for example.
- **git**, and a project that is a git repository.
- **The GitHub command line, `gh`, signed in:** `gh auth login`. The framework's repository is private, so your account needs read
  access to it. Check with `gh repo view tamnk74/aidlc-framework`.

The commands below are for macOS, Linux and WSL.

## Install

From the root of your project:

```sh
gh api -H "Accept: application/vnd.github.raw" repos/tamnk74/aidlc-framework/contents/install.py | python3 - install . --ci
```

`--ci` adds the GitHub workflow and the pull request template; leave it out if you do not want them. Every option of
[Install a project](/aidlc-framework/install/install/) works here.

It ends with two checks, and both must say `ok`:

```
  ok   config: config OK
  ok   framework: Result: PASS (0 error(s), 0 warning(s))
```

Then commit what it wrote, open the project in Claude Code and run `/aidlc-adopt`.

### Read it before you run it

To look at the installer first, save it, read it, then run it:

```sh
gh api -H "Accept: application/vnd.github.raw" repos/tamnk74/aidlc-framework/contents/install.py > /tmp/aidlc-install.py
less /tmp/aidlc-install.py
python3 /tmp/aidlc-install.py install . --ci
```

## Install a chosen version

`--ref` takes a branch, a tag or a commit. Without it, `install` and `upgrade` give you the latest release. For a team, name a tag or a commit, so everyone gets the
same files, also after the next release:

```sh
gh api -H "Accept: application/vnd.github.raw" repos/tamnk74/aidlc-framework/contents/install.py | python3 - install . --ci --ref <tag or commit>
```

## Upgrade, status and uninstall

The same command, with another word:

```sh
gh api -H "Accept: application/vnd.github.raw" repos/tamnk74/aidlc-framework/contents/install.py | python3 - upgrade . --dry-run    # see what would change
gh api -H "Accept: application/vnd.github.raw" repos/tamnk74/aidlc-framework/contents/install.py | python3 - upgrade .
gh api -H "Accept: application/vnd.github.raw" repos/tamnk74/aidlc-framework/contents/install.py | python3 - status .
gh api -H "Accept: application/vnd.github.raw" repos/tamnk74/aidlc-framework/contents/install.py | python3 - uninstall .
```

`status` says which version is installed, where it came from and whether there is a newer release. An upgrade never overwrites what you edited; see
[Upgrade, status and uninstall](/aidlc-framework/install/upgrade/).

Tired of typing it? Add this to `~/.zshrc` or `~/.bashrc`, then use `aidlc install . --ci`, `aidlc upgrade .` and so on:

```sh
aidlc() {
  gh api -H "Accept: application/vnd.github.raw" repos/tamnk74/aidlc-framework/contents/install.py | python3 - "$@"
}
```

## Without gh

Use a token that can read the repository's contents, for example in CI:

```sh
export GH_TOKEN=...      # from your secret store, never written in a file you commit
curl -fsSL -H "Authorization: Bearer $GH_TOKEN" -H "Accept: application/vnd.github.raw" \
  https://api.github.com/repos/tamnk74/aidlc-framework/contents/install.py | python3 - install . --ci
```

If the repository becomes public, no sign-in is needed:

```sh
curl -fsSL https://raw.githubusercontent.com/tamnk74/aidlc-framework/main/install.py | python3 - install . --ci
```

**No network?** On a machine that has access, run `gh api repos/tamnk74/aidlc-framework/tarball/<tag> > aidlc.tar.gz`, with the tag of a release. Copy it and
`install.py` over, then run `AIDLC_ARCHIVE=aidlc.tar.gz python3 install.py install .`.

**Your own fork?** Set `AIDLC_REPO=owner/name`, and use that name in the command. Set it in a clone of the fork too: `install` and `upgrade`
take the releases of that repository.

## If it does not work

| You see | Do this |
|---|---|
| `gh: Not Found (HTTP 404)`, and nothing is installed | Your account cannot read the repository, or `gh` is signed in as someone else: `gh auth status` |
| `could not download ... at '...'` | The lines under it say what was tried. Check the spelling of `--ref`, then your access |
| `AI-DLC needs Python 3.11 or newer` | Put a newer Python after the pipe: `... \| python3.12 - install .` |
| `CERTIFICATE_VERIFY_FAILED` | Python has no certificates: on macOS run `Install Certificates.command` from its folder, or sign in with `gh` |
| `already has the framework installed` | Use `upgrade` |
