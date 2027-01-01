---
title: The guard
description: The hook that stops an agent from pushing, tagging, merging or recording an approval on its own.
---

Rules in an instruction file can be missed. The guard is a Claude Code hook, `.claude/hooks/aidlc_guard.py`, that runs before
each tool call and holds the rules that matter most: people approve (R4), no self-review (R6), people deploy (R9).

| Claude tries to | The guard |
|---|---|
| `git push`; merge or approve a pull request | Refuses; you can [allow pushes of work branches](#let-the-agent-push-its-branches) |
| Create or delete a version tag; publish a release | Refuses |
| Merge into the default branch, or move it by hand | Asks you |
| Add or change a row in `gates.md` with the Edit tool | Asks you, and shows the row |
| Add a row approved in advance, in [strict mode](/aidlc-framework/gates/#strict-mode) | Refuses |
| Write `gates.md` from the shell or a script | Refuses |
| Change the guard or `.claude/settings.json` | Asks you; from the shell, refuses |

A refusal holds in every permission mode. Where it would ask, it refuses instead for a sub-agent, and in the
`bypassPermissions` and `dontAsk` modes, where a prompt may not reach you.

Not everything is held this strongly. [Rules R1-R12](/aidlc-framework/reference/rules/) says for each rule whether it is blocked, checked, read
or only asked for.

## When it asks

Read the row or the command, and allow it only if it is what you said. For a gate, your click is the confirmation: check
the name, the decision and the scope.

## Change it

In `aidlc/config.toml`, each of these is `"deny"` or `"ask"`:

```toml
[guard]
push = "deny"
tag = "deny"
merge = "ask"
```

### Let the agent push its branches

Put this in `aidlc/config.local.toml`, which is yours and is not committed. In `aidlc/config.toml` it has no effect.

```toml
[guard]
agent_push = true
```

The main session may then push a branch whose name starts with `feature/`, `feat/`, `bugfix/`, `fix/`, `hotfix/`, `chore/`, `docs/`,
`refactor/`, `test/`, `perf/`, `style/`, `build/`, `ci/` or `spike/`. It also holds in the worktrees of that checkout. Everything else is
refused as before: the default branch, `develop`, `release/` and any other name, a force push, a delete, a tag, a merge of a pull
request, and any push by a sub-agent. [Strict mode](/aidlc-framework/gates/#strict-mode) and team mode switch it off.

### Let the agent merge its own work (solo)

```toml
[guard]
agent_merge = true        # in aidlc/config.local.toml, which is yours and is not committed
```

The main session may then merge a work branch into the default branch without a pull request or a prompt, after
`verify_merge.py` has run the project's `[commands] baseline` (or `test`) on that exact commit and it passed. The command is read
from the default branch, the branch must already hold everything on it, and a new commit needs a new run. Pushing the default
branch stays refused, as do other ways of moving it. Strict and team mode switch it off.

What it does not give you: a person's review. The tests are the ones the agent wrote or changed on that branch, so read what was
merged when it matters.

A project installed before the guard existed has no `[guard]` table: these are the defaults. To take the guard out, delete its
entry from `.claude/settings.json`; the doctor then warns, and `install.py upgrade <project> --restore` brings it back.

## Add it by hand

When the installer says your `.claude/settings.json` could not be edited, add this entry under `hooks.PreToolUse`:

```json
{
  "matcher": "^(Bash|PowerShell|Edit|Write|MultiEdit|NotebookEdit)$|^mcp__.*(merge|push)",
  "hooks": [
    {
      "type": "command",
      "timeout": 30,
      "command": "[ ! -f \"$CLAUDE_PROJECT_DIR/.claude/hooks/aidlc_guard.py\" ] || python3 \"$CLAUDE_PROJECT_DIR/.claude/hooks/aidlc_guard.py\""
    }
  ]
}
```

## The commit check

A build made before G2 marks each commit `Built-ahead: <who asked>`. On a work branch the check takes it, also in team or
strict mode; the merge still needs the gates, and a rejected G2 is not passed.

The guard, like `CLAUDE.md`, loads only in a session started in this project. An agent started in another folder can still edit
and commit here. The commit check is a git hook, so it runs for every commit in the clone:

```bash
python3 ~/aidlc-framework/install.py upgrade <project> --commit-hook
```

When a commit has product code and names no approved, open work, it says why. `[develop] lane = "fail"` in `aidlc/config.toml`,
or [strict mode](/aidlc-framework/gates/#strict-mode), makes it refuse instead. A missing or broken `python3` never blocks a commit. Git hooks are not cloned, so each clone needs the
command once. If you have a `commit-msg` hook already, or set `core.hooksPath` (husky does), the installer writes nothing and prints
the line to add. To turn the check off, delete `.git/hooks/commit-msg`.

## What it does not do

- **It is not a sandbox.** It reads the text of a command. A script that pushes, or a file name hidden in a variable, gets past it.
  Turn on branch protection with a required review: that is the control nobody can talk around.
- **It does not know your deployment commands.** Pushes, tags and releases are refused; `terraform apply` is not recognised. Keep production
  credentials out of the agent's environment.
- **It covers Claude Code only.** Your own terminal, CI and other tools are not checked.
- **It does not check `Approved by:` and `Reviewed by:` lines** in plans and review records. Read those yourself at the gate.
