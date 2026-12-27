# Working on the AI-DLC framework

How a change gets into the framework, and how changes become a version that projects install. It is for maintainers, and for
coding agents working in this repository.

- **`main` is always ready to release.** Work happens on a branch and reaches `main` through a pull request.
- **A version is a tag**, such as `v0.2.0`. Projects install a tag, not `main`.
- **An agent may prepare everything. A person merges, tags and publishes.** The guard hook is not installed in this repository, so
  nothing stops an agent here. It has to follow the rule.

## 1. Make a change

**Start from a problem.** Say in an issue or in the pull request what happened in a real project, what should have happened, and how
you know. Write "a project", not its name: a test refuses product names in this repository.

**Branch from `origin/main`**, in a worktree if other work is open:

```bash
git fetch origin
git worktree add ../aidlc-framework-<topic> -b feat/<topic> origin/main     # or fix/<topic>
```

**Keep it to one purpose.** The framework asks projects to stay under 400 changed lines of code, or 800 with tests. Do the same here,
or say in the pull request why it could not be split.

**Do what the kind of change needs:**

| You change | Also do this |
|---|---|
| A script, or `install.py` | Add a test that fails without your change. Then run `python3 tools/to_node.py`, which writes the Node.js version from it (`node/`, `install.mjs`), and commit both. Never edit those by hand |
| Python a script did not use before | `tools/to_node.py` stops at what it cannot convert, with the file and line. Write it in a simpler way, or teach the tool or its library, `tools/node/aidlc_rt.mjs` |
| A checker | Test one sample that passes, one that fails, and one with nothing to read, which must fail too |
| A check, so that a project that passed before can now fail | Say so in the changelog, with what the project has to do |
| The name of a command, config key, option or file format | Keep reading the old one for at least one minor version |
| A file in `templates/` | Give the step to do by hand in the changelog. Installed projects never receive template changes |
| The list of skills, agents or commands | Follow [Maintain the framework](runbook/src/content/docs/operate/maintain.md), and correct the counts in `README.md` |
| The installer's options, or the steps of a phase | Update its page in `runbook/src/content/docs/` |

**Before you open the pull request:**

1. `python3 tests/run_all.py` ends with `Result: PASS`. It takes about two minutes; add a word to run only the tests that match it.
   If you changed a script, `python3 tests/run_all.py --node` passes too: the same tests, on the Node.js version (Node.js 22.13 or newer).
2. `pnpm check` passes in `runbook/`, if you changed `framework/`, `templates/` or `runbook/`. The pull request does not run it, so a broken
   docs site would only show after the merge.
3. `CHANGELOG.md` has a line under `## Unreleased` that starts with **New:**, **Changed:** or **Fixed:** and says what a user will notice.

**Review.** Someone who did not write the change reads it. For a change an agent wrote, that can be the person who merges it. For a change
you wrote by hand with nobody else to ask, have an agent review it in a new session, and put its findings in the pull request.

Read these line by line, whatever the size of the change:

| Files | Why |
|---|---|
| `install.py` | It writes and deletes files in other people's projects |
| `tools/to_node.py`, `tools/node/aidlc_rt.mjs` | Every Node.js script comes from them. The generated files need no reading of their own |
| `framework/.claude/hooks/` | A mistake lets an agent push, or blocks ordinary work |
| `aidlc_gate.py`, `aidlc_specs.py`, `aidlc_develop.py` | Every gate relies on them, so one silent pass here is a silent pass everywhere |
| `templates/ci/`, `.github/workflows/` | They run with a token |

**Merge** with a merge commit once the tests pass on every Python and Node.js version. Then delete the branch and its worktree.

## 2. Choose the version number

| Version | When |
|---|---|
| Patch, `0.2.1` | Only fixes. No project has to do anything, and nothing that passed before can fail |
| Minor, `0.3.0` | Anything else: something new, a stricter check, a renamed or removed command, key, option or format |
| `1.0.0` | The first version whose commands, config keys and file formats are stable. After it, a change that breaks a project is a major version |

Between releases, `VERSION` on `main` is the next minor version with `-dev`, such as `0.3.0-dev`. An unreleased copy then shows as one
in `install.py status`.

## 3. Release

**When:** a planned piece of work is finished, or `main` has held unreleased changes for two weeks. Release a fix for a check that wrongly
passes, or for lost files, the same day.

### Prepare it

1. **Branch.** `main` is green, and nothing else merges until the tag is pushed.

   ```bash
   git fetch origin
   git worktree add ../aidlc-framework-release -b release/0.2.0 origin/main
   cd ../aidlc-framework-release
   ```

2. **Set the version.** Write `0.2.0` in `VERSION`.
3. **Finish the changelog.** Rename `## Unreleased` to `## 0.2.0 (YYYY-MM-DD)`. Start the section with **After you upgrade**: what can now fail,
   and what to add by hand.
4. **Test it.** `python3 tests/run_all.py`
5. **Try it on a real project**, on a branch of that project:

   ```bash
   python3 install.py upgrade <project> --local --dry-run     # without --local it installs the last release
   python3 install.py upgrade <project> --local
   python3 install.py status <project>
   ```

   Both checks at the end say `ok`, `/aidlc` still shows the right state of its features, and every new failure is one the changelog
   announces. For a minor version, also take one small change to G3 with `/aidlc-fast`.

6. **Open the pull request**, with the name of the version and the result of step 5 (not the project's name). A person reviews and merges it.

### Publish it

A person does this part.

7. **Tag the merge.** The second command must print `0.2.0`.

   ```bash
   git fetch origin
   git show origin/main:VERSION
   git tag -a v0.2.0 origin/main -m "v0.2.0"
   git push origin v0.2.0
   ```

8. **Publish the notes** from the changelog:

   ```bash
   git show v0.2.0:CHANGELOG.md | awk '/^## /{p=($2=="0.2.0")} p' | tail -n +2 |
     gh release create v0.2.0 --verify-tag --title v0.2.0 --notes-file -
   ```

9. **Install it as a user would**, in an empty git project. `status` must say `0.2.0 ... (current)`.

   ```bash
   gh api -H "Accept: application/vnd.github.raw" "repos/tamnk74/aidlc-framework/contents/install.py?ref=v0.2.0" > /tmp/aidlc-install.py
   python3 /tmp/aidlc-install.py install . --ci --ref v0.2.0
   python3 /tmp/aidlc-install.py status . --ref v0.2.0
   ```

10. **Open the next version.** In a small pull request, set `VERSION` to `0.3.0-dev` and add an empty `## Unreleased` to the changelog.
11. **Upgrade the projects** with `upgrade . --ref v0.2.0`, each in a pull request of its own.

## 4. When a release is bad

**Never move or reuse a tag.** A project that installed it would have different files under the same number. Release a new patch instead, and
say in the old release's notes which version replaces it.

**A project can go back** by upgrading to the older tag:

```bash
python3 /tmp/aidlc-install.py upgrade . --ref v0.2.0
```

Framework files return to that version and edited files are kept, as in any upgrade. Project files, such as `aidlc/config.toml` and the
specs, are not changed back.

**Fix it on `main`** and release the next patch from there. If `main` already holds work that is not ready for a patch, branch from the tag
instead (`git switch -c release/0.2.1 v0.2.0`), then fix, prepare and tag on that branch, and merge it back into `main`.

## Set up once on GitHub

- **Protect `main`:** changes only through a pull request, with the checks `test (3.11)` and `test (3.13)` required, and no force pushes.
- **Protect tags that match `v*`:** nobody can move or delete one.
