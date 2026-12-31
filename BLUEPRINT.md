# Blueprint: building the AI-DLC framework

Status: Draft, 2026-12-26

This is the plan for building the AI-DLC framework from nothing: what to build, how the parts fit, which formats to fix
first, the order to build in, and how to know each step is done. It is for an engineer, or a coding agent, who has not
worked on it before.

A working version exists in this repository. Where this page gives a size, it was measured on `origin/main` at `e6f3334`,
so you know how big each part turned out. The build order is a recommendation drawn from what went wrong the first time
(section 7). It is not the order the reference was built in.

## 1. What to build

AI agents write code faster than people can check it. The intent, the decisions and the approvals stay in a chat that
nobody can read later. The framework moves them into files in the repository, checks them with scripts, and
stops at five points for a person to decide.

It is a package that installs into any git project and changes how Claude Code works there. When it is done:

- A request, typed as a command or in plain words, gets a feature folder and an ID before any product code is written.
- Work passes five gates, G1 to G5. Scripts prepare the evidence, and a named person approves.
- Every requirement can be followed by ID to its test, its commit and its release.
- An agent cannot push, tag, or record an approval on its own through the usual commands.
- A new session, or a new person, can continue the work by reading the files.

**Limits that shape every decision**

| Limit | Why |
|---|---|
| Claude Code only | Skills, agents, commands and hooks use its `.claude/` layout |
| Python 3.11+ or Node.js 22.13+, with no packages | A checker must run in any project without installing anything. The scripts are written in Python, and the Node.js ones are generated from them (step 10). The one exception is the OpenAPI check in Python, which needs PyYAML for YAML files |
| All state is Markdown, CSV, JSON and TOML in git | People can read it, review it in a pull request, and see its history |
| No product, stack or port named in the core | The same package has to fit every project. Project facts come from one config file |

**Not in scope:** a hosted service, a CI system, deployment by an agent, or a security sandbox.

## 2. How it fits together

There are four layers. Each one catches what the layer above it misses.

| Layer | Made of | What it does | Where it fails |
|---|---|---|---|
| **Instructions** | The rulebook, skills, personas, slash commands, a block in `CLAUDE.md` | Tell the agent how to do each step | The agent can skip or misread them |
| **Records** | `aidlc/specs/NNN-slug/`, `aidlc/config.toml` | Hold the spec, the decisions, the approvals and the project's facts | Only as true as the last edit |
| **Checks** | Scripts (Python, or the Node.js ones made from them), run by skills, gates and CI | Read the records and git, and report PASS, WARN or FAIL | See only what they are pointed at |
| **Stops** | The guard hook, an optional commit hook, branch protection on the server | Refuse an action, or ask the person first | The guard reads command text, so a script that pushes gets past it. Only the server cannot be bypassed |

**Put each rule in the strongest layer that can hold it.** An instruction alone is not a control:

| Rule | Instruction | Check | Stop |
|---|---|---|---|
| No product code without an approved spec | `CLAUDE.md` block | `lane_check.py`, G3 pack | Commit hook (optional) |
| Only people approve | Every gate command | The doctor finds `Validated` documents with no gate row | Guard asks before a gate-log edit |
| Nobody reviews their own change | Review skill | `pr_review_check.py` reads the pull request | Branch protection |
| Never weaken a test to make it pass | Coder's brief | Red run recorded before green; mutation gate | None: the reviewer |
| No merge without its gates | Gate commands | `aidlc_gate.py merge` in CI | In strict mode, a required CI check |
| People deploy | Launch skills | `pipeline_check.py`, G5 pack | Guard refuses pushes and tags |

**One step, end to end:**

1. A person types a command, for example `/aidlc-spec 003 UOW-1`.
2. The command names a role and a skill. The agent loads both.
3. The skill reads the documents the step depends on, then writes one document as `Status: Draft`.
4. The skill runs its checker, and the agent fixes what fails.
5. At a gate, `aidlc_gate.py` runs all the checks for that gate and prints one table.
6. A named person approves in the conversation. Only then is a row added to `gates.md`.

**Repository layout**

```
framework/                      the core, in the layout it is installed in
  .claude/skills/<skill>/       SKILL.md, references/ (templates), scripts/ (checkers), tests/
  .claude/agents/               personas and sub-agents
  .claude/commands/             slash commands
  .claude/hooks/                the guard and the commit check
  docs/aidlc/                   the command list, for people
templates/                      project files the installer writes once
profiles/<name>/                optional files laid over the core
install.py                      install, upgrade, status, uninstall
node/, install.mjs              the Node.js version, generated; never edited by hand
tools/                          the converter that writes it, and the library its scripts share
tests/                          installer tests and the parallel runner
runbook/                        the docs site, with tables generated from framework/
```

## 3. The process it implements

| Phase | Turns | Into | Gate | Who approves |
|---|---|---|---|---|
| 1 Analyze | An intent | Requirements, stories with Given/When/Then criteria, units of work, a brief | **G1** Requirements Signoff | Product Owner |
| 2 Ideate | The brief | Decisions, screens, contracts, test cases, a spec per unit, tasks | **G2** Spec Freeze | Architect, Product Owner, QA lead, and Design lead if there is a UI |
| 3 Develop | One ticket | An approved plan, a failing test, code, a review | **G3** Code Review, per change | A developer who did not write it |
| 4 Launch | A release candidate | Test evidence, a rehearsed rollback, a staged rollout | **G4** Release Readiness, **G5** Deployment Approval | Product Owner and QA lead, then the release approver |
| 5 Curate | Production signals | Incident reviews, learned rules, the next intent | The next G1 | Product Owner |

**Lanes** keep small work small. Choose the smallest one that fits.

| Lane | For | What is shorter |
|---|---|---|
| Feature | Several stories, or anything touching a high-risk file | Nothing |
| Fast lane | One story, at most five criteria, low-risk files, undone by `git revert` | One page and one approval cover G1 and G2 |
| Bug fix | A known defect | Failing test, fix, G3 |
| Spike | A question the spec cannot answer yet | Produces a decision, never shipped code |
| Change request | A frozen spec has to change | Impact, decision, then only the affected steps again |
| Security fix | A vulnerability | Bug fix, plus a threat entry and a security test |

**Risk tiers** set how closely a change is read. A table maps path patterns to tiers: 1 (docs and tests), 2 (ordinary
code), 3 (authentication, money, personal data, migrations, CI). An agent may build Tier 1 and 2 unattended. Tier 3 needs a
threat model, a line-by-line human review and the mutation gate.

**Thirteen agents of two kinds.** Six are personas the main session takes on, because they talk to the person: Product
Owner, Designer, Architect, Developer, QA, Operations. Seven are sub-agents that start with a fresh context, so they do not
inherit the author's view: independent analyst, design critic, independent QA, code reviewer, release critic, incident
triage, and the coder. Sub-agents report. None of them approves.

**Runs.** One command does every step to the next gate and collects its questions into rounds: two before
G1 and one before G2, instead of a stop after each step. Only something that cannot wait, such as restricted data, interrupts it.

**Strict mode.** One project setting decides how firmly the gates hold:

| | Strict off | Strict on |
|---|---|---|
| Approving a gate in advance ("do it all, don't ask me") | Allowed. The row says `by standing delegation`, and the status shows it as read by nobody until a person reads it | Not allowed. The gate stays open until a named person approves the evidence |
| Merging a change that lacks a gate | Allowed. CI lists what is missing | CI fails |

- **An approval in advance changes who is asked, not what is written.** The spec, tests and evidence are the same in both modes.
- **Turning strict off loosens nothing else.** The guard still refuses pushes and tags, and a person still deploys.
- **A merge needs only the gates its content has reached.** A pull request with just a spec is not held up. A commit with
  product code needs G1, G2 for its unit, and a G3 that names its task. G4 and G5 come after the merge.
- **Code in no lane has no gate at all,** so strict mode stops it at the merge.
- **Turning strict on reopens earlier advance approvals** until a person approves them. Features already merged are not blocked,
  because the merge check reads only the features a branch touches.

The full rules are in the
[rulebook](framework/.claude/skills/aidlc-workflow-status/references/framework.md).

## 4. Formats to fix first

Every skill and script depends on these. Changing one later means changing all of them, so agree on them before step 1.

**IDs.** A fixed prefix and a number, local to a feature folder. Decision records (`ADR-nnnn`) are the exception: they are
numbered across the whole project. Outside its folder an ID carries the feature number: `003/US-001.2`. The
core chain is:

`FR` requirement → `US` story → `US-n.m` criterion → `TC` test case and `T` task → commit → `DEF` defect

**The feature folder.** `aidlc/specs/NNN-slug/` with `inception/`, `design/`, `construction/`, `qa/`, `operations/` and
`gates.md`. What is true across features lives in `aidlc/specs/system/`.

**Document status.** Every document a gate approves has a line `Status: Draft` or `Status: Validated on <date>`.

**The gate row.** One Markdown table per feature. It is only ever added to:

```markdown
| Gate | Date | Decision | Approver | Scope | Evidence | Notes |
|---|---|---|---|---|---|---|
| G2 | 2026-12-11 | approved-with-conditions | Minh (Architect) | UOW-1 | tc_check clean | ADR-0003 still proposed |
```

The decision is `approved`, `approved-with-conditions` or `rejected`. An approval given in advance has `by standing delegation`
after the name in the Approver cell. A later row by that person for the same gate and scope settles it.

**Commit trailers.** `Task: 003/T-012` or `Fixes: DEF-0004`, plus a `Co-Authored-By` line naming the model when an agent
wrote it. A code commit that names no model counts as written by hand, so its author cannot sign its review.

**The checker contract.** Every checker follows it, so the gate pack can run any of them:

| Part | Rule |
|---|---|
| Call | `python3 <script> --root 003`, or `node` with the `.mjs` script. The value may be a number, a folder name or a path |
| Output | One `FAIL:` or `WARN:` line per finding, naming the ID or file and the fix. The last line is `Result: ...` |
| Exit code | 0 when clean, 1 on any FAIL |
| Nothing to read | **FAIL**, never PASS. An empty document is not a clean one |
| A project fact is not configured | Print `skipped: <why>`. Never pass silently |
| Side effects | None on what it judges. It may write its own evidence file, such as `T-012-red.json` |

Three reference checkers do not print the `Result:` line yet: `openapi_check.py`, `tasks_check.py` and `release_gate.py`.

**A skill** is `SKILL.md` with `name` (equal to its folder) and `description` (what it does, and the phrases that should
trigger it), then numbered steps, the checker command and the rules it cites. Templates go in `references/`.

**A command** is one Markdown file. It names the role, the skill and the place to stop. A person types it.

**The config.** `aidlc/config.toml` holds project facts: commands, paths, thresholds, who to ask at each gate. A local,
git-ignored file can override it. Scripts read it through one module.

**The strict setting** is one line in that file:

```toml
[gates]
strict = false    # true: no approval in advance, and no merge that lacks a gate
```

The stricter of the branch and the default branch counts, and the local file cannot turn it off. Otherwise a change could
loosen the rules for itself. The reference reads `[review] source` the same way.

**The install manifest.** `aidlc/.framework-manifest.json` records the version and a SHA-256 for each installed file, so an
upgrade can tell a file the user edited from one they did not.

## 5. Build plan

Build one thin path from intent to reviewed code first, install it in a real project, and then widen it phase by phase.

```mermaid
flowchart LR
  S0[0 Formats] --> S1[1 Core]
  S1 --> S2[2 Fast lane]
  S2 --> S3[3 Installer]
  S3 --> S4a[4a Product level]
  S3 --> S4b[4b Analyze]
  S4a -. an epic .-> S4b
  S4b --> S5a[5a Ideate]
  S4b --> S5b[5b Design]
  S5a --> S6[6 Develop]
  S5b --> S6
  S6 --> S7[7 Launch]
  S7 --> S8[8 Curate]
  S3 --> S9a[9a Knowledge hub]
  S3 --> S10[10 Node.js version]
  S6 --> S9b[9b Audit]
```

| Step | Skills | Commands | Python lines | Skill and command text, lines |
|---|---:|---:|---:|---:|
| 1 Core | 1 | 3 | 2,011 | 1,687 |
| 2 Fast lane, gate pack, guard | 4 | 8 | 2,652 | 507 |
| 3 Installer and adoption | 1 | 1 | 971 | 389 |
| 4a Product level: research, PRD, epics, roadmap, planning rounds | 8 | 10 | 1,080 | 1,212 |
| 4b Analyze | 8 | 9 | 1,069 | 1,378 |
| 5a Ideate: architecture, breakdown, tests, plan | 14 | 11 | 1,586 | 1,698 |
| 5b Ideate: product design | 12 | 4 | 1,451 | 1,407 |
| 6 Develop | 6 | 6 | 948 | 526 |
| 7 Launch | 8 | 11 | 1,435 | 607 |
| 8 Curate | 10 | 14 | 2,209 | 893 |
| 9 Knowledge hub and audit | 4 | 2 | 3,762 | 582 |
| **Total** | **76** | **79** | **19,174** | **10,886** |

Tests are extra: about 8,900 lines and 551 tests in the reference. The agent files add 593 lines. Step 10 is not in the table:
its converter is about 1,200 lines of Python, its library about 2,300 lines of JavaScript, and the generated files hold about 30,000.

Steps 0 to 3 make a usable small product. Steps 0 to 6 cover intent to reviewed code. Steps 7 to 9 can wait until a team is
releasing with it. Step 10 can wait until a team without Python wants the framework.

### Step 0: Formats

- Write section 4 into the rulebook, with rules R1 to R12 and the gate table.
- Write one sample feature by hand: two stories, five criteria, test cases, tasks and a gate log. It becomes the test
  fixture.

**Done when** a second person can say from the sample alone which criterion each task serves and what is still unapproved.

### Step 1: Core

- `aidlc_config.py`: load, validate, and create a feature folder with a number that is free on every branch and worktree.
  One function, `strict()`, answers for every script.
- `aidlc_specs.py`: the **only** reader of the specs. Every other script imports it.
- `aidlc_status.py`: where each feature is, and the next step.
- `aidlc_doctor.py`: is the framework consistent with itself, and are the specs consistent?
- Commands: `/aidlc`, `/aidlc-new`, `/aidlc-next`.

**Done when**

- The status of the sample feature is right at each stage, as you remove its documents one at a time.
- The doctor fails on a duplicate ID, a `Validated` document with no gate row, and a documented command that is not installed.
- A table with an unknown row, a missing rule line or an escaped `\|` still reads correctly.

### Step 2: Fast lane, gate pack and guard

The first complete path: intent, one page, approval, failing test, code, review.

- `aidlc-fast-lane` with `change_check.py`. The approval stores a fingerprint of the page, so an edit voids it.
- `test_first.py` (red before green), `batch_check.py` (size cap, trailers), `tier_check.py`, `diff_guard.py`.
- `aidlc_gate.py` for G1, G2 and G3, and `aidlc_gate.py merge` for what a branch still lacks. Both follow strict mode.
- `aidlc_guard.py`: refuse push, tag and pull request merge; ask before a gate-log edit or a merge into the default
  branch; refuse both to sub-agents.
- `lane_check.py`: list the commits with product code that belong to no approved work. Add the optional commit hook.
- The Developer persona and the reviewer sub-agent.

**Done when**

- One real small change goes from a sentence to a G3 pack with one approval before the code.
- G3 fails when the page was edited after approval, the diff leaves the page, or a Tier 3 file is touched.
- A red run that failed on a missing module is not accepted as a failing test.
- The guard refuses `git push` and a shell write to `gates.md`, and still allows reading that file.
- With strict off, a feature approved in advance reaches G3 and is shown as unread. With strict on, the same feature fails at G1.
- With strict on, `aidlc_gate.py merge` exits 1 for finished code with no G2 and for a commit in no lane, and 0 for a spec on
  its own. With strict off it exits 0 and lists the same gaps.
- A branch that sets `strict = false` is still judged as strict when the default branch says `true`.

### Step 3: Installer and adoption

- `install.py` with `install`, `upgrade`, `status` and `uninstall`. It works from a clone or as a single downloaded file.
- Project detection: stack, commands, default branch, first risk tiers.
- Upgrade rule: replace a file nobody edited; keep an edited one and write ours beside it as `<file>.new`.
- `/aidlc-adopt`: lists what the project still has to say, and fills it in with the owner. It asks about strict mode.
- The CI workflow template, and the test that the core names no product. The workflow always runs the merge check. A failed
  check only blocks a merge when branch protection requires it, so `/aidlc-adopt` says to turn that on with strict mode.

**Done when**

- Uninstall removes every framework file and keeps the project's code, specs and config. It says what it leaves behind.
- An upgrade never overwrites an edited file, and `--dry-run` writes nothing.
- The installed CI workflow passes on a new Node project and a new Python project.

**Stop here and use it on a real project** before going on. Most of the faults in section 7 only showed up in real use.

### Step 4: Product level and Analyze

4a covers what comes before a feature: why build it, for whom, and what comes first. 4b turns one feature's intent into
requirements, and needs nothing from 4a. If your first users only bring single features, build 4b first. Both use the Product
Owner persona.

**4a: Product level**

- Four skills: market research, PRD, epics with user stories, and a roadmap. Each also works alone, so a complex request can go
  straight to epics. `/aidlc-product` takes them in turn, and says so when the work is a single feature and does not need them.
- The documents live in `aidlc/product/<initiative>/`, with one `roadmap.md` for all initiatives. They open no gate. A named person
  approves each one (`Status: Approved by <person> on <date>`), and G1 stays per feature.
- `aidlc_product.py`: the only reader of these documents, for the checker and the status. `product_check.py`: one checker for all
  four, and for the links between them.
- The hand-over: one epic becomes one feature folder. `/aidlc-new <initiative>/EP-1` creates it, and the epic and the feature name
  each other.
- Later, when several initiatives must be ready by a date: a planning round. Four more skills (the round itself, technical assessment,
  business alignment, capacity check), one reader (`aidlc_planning.py`) and one checker (`planning_check.py`), which adds up each team's
  time. The deadlines are warnings, and nothing here is a gate.

**Done when** an idea becomes a list of epics that a person approved, and the first epic becomes a feature folder; the checker
fails on a finding with no source, an objective with no number, a Must capability that no epic serves, and a feature that cites
an epic that does not exist; and the status names the next step while there is no feature yet.

**4b: Analyze**

- Eight skills: extract sources, synthesize, write requirements, risks, gaps, question sweep, validate, brief.
- Checkers for sources, risks, gaps and the brief. `aidlc_trace.py` for the ID chain.
- `aidlc_run.py`: plans every step to the gate and keeps the questions for rounds.
- The independent analyst.

**Done when** one run takes a real intent to a G1 pack with no FAIL, in two planned rounds of questions; the run
continues in a new session; and every requirement cites a source or is marked as an assumption.

### Step 5: Ideate

5a and 5b can be built at the same time.

- **5a:** decisions first (options, a critic who argues against the favourite, a person's choice), then architecture,
  contracts, threat model, test cases, a spec per unit, tasks and change requests.
- **5a, for work too complex to slice into tasks:** three more skills, between the decisions and the contracts. Build them last;
  ordinary features never need them.
  - Technical breakdown: components with one owner for each piece of data, and an agreed seam for every dependency.
  - Spike: one question, with its pass mark and time box written before the experiment. Its code is never merged. It also serves
    the Spike lane.
  - Build sequence: steps that each merge, leave the system working and can be undone. A step that cannot be undone is marked.
  - `breakdown_check.py` and `spike_check.py`. The G2 pack runs each one only when its document exists.
- **5b:** design brief, visual direction, prototype, screen specs, HTML screens, critique, traceability, and the UI code check
  that G3 uses.
- Personas: Architect, QA, Designer. Sub-agents: design critic, independent QA.

**Done when** G2 fails if any Must criterion has no test case or task, and any decision has no person's name; a coder sub-agent can
build a unit from its spec without asking a question; a change request lists every ID it affects; and the breakdown check fails
on data with two owners, a dependency cycle, and a step that needs a later one.

### Step 6: Develop

- Ticket, plan, build, review and delivery report, one ticket at a time.
- The coder sub-agent, in its own git worktree, for Tier 1 and 2 only.
- The mutation gate for Tier 3: change the code on purpose and see whether the tests notice.
- `pr_review_check.py`: read the approval from the pull request. A signed record replaces it for someone working alone.

**Done when** a ticket built unattended passes G3 with a human review; a change with no plan approved before its first commit
fails; and a critical module that no mutation tool covers **fails** instead of being skipped.

### Step 7: Launch

- Release manifest, full test run on the exact commit, release critic, readiness report (G4).
- Pipeline check, data migrations, rollback **rehearsal**, staged rollout, smoke test (G5).
- The Operations persona and the release critic.

**Done when** G4 fails if results come from a different commit, and G5 fails if the rollback was not rehearsed on this release
candidate or the pipeline lets an agent deploy.

### Step 8: Curate

- Log analysis, incident triage and review, learned review rules with test fixtures, documentation drift, technical debt,
  metrics, retrospective.

**Done when** one real defect has become a learned rule that catches a bad example and ignores a good one, and the next intent
cites the evidence it came from.

### Step 9: Knowledge hub and audit

- **9a:** scan any repository and database schema (never rows) into pages about how the system works today. Build it earlier
  if your first users have large existing codebases. It needs only step 3.
- **9b:** the framework's own cost: tokens, time and rework per skill, read from session transcripts.

**Done when** CI fails if a generated page no longer matches the code, and the audit names the most expensive skill of a
real feature.

### Step 10: Node.js version

For a project that has Node.js and no Python. The Python scripts stay the only source, so a fix is made once.

- `tools/to_node.py`: writes each script again as JavaScript, the installer as `install.mjs`, and stops, naming the file and line,
  at Python it cannot convert. From this step on, every script has to stay within what it understands.
- `tools/node/aidlc_rt.mjs`: a library written by hand for what the scripts need of Python, such as ordered dicts, its regular
  expressions, argument parsing and, for OpenAPI files, YAML. No npm packages.
- Both installers take `--runtime python|node`. An upgrade keeps what the project has unless told otherwise. A switch changes the
  guard and the commit check, keeps a script the project edited, and lists the project's files that still call the old ones.
- `tests/run_all.py --node` runs the same suites against the Node.js scripts, and `tests/test_node_library.py` compares the
  library's answers with Python's.

**Done when** a project with no Python installs, passes the doctor and never calls `python3`; the same suites pass on both
versions; and a test fails when a generated file no longer matches its source.

**The docs site grows with each step.** Generate its command, skill and gate tables from `framework/`, so they cannot drift.

## 6. How to test it

| Test | Proves |
|---|---|
| Unit tests per checker, one passing and one failing sample each | The checker can fail. A check nobody has seen fail is not a check |
| Every suite run from an **installed copy** in a temporary project | It works where users have it, not only in this repository |
| Installer tests: install, upgrade with edits, dry run, uninstall | User files are safe |
| Guard tests: a table of commands with the expected answer | The stops hold, and ordinary reading is not blocked |
| Each gate and merge test in both modes, strict on and off | The switch changes what it should, and nothing else |
| Neutrality test: search the core for product names | It stays usable everywhere |
| Every suite again against the Node.js scripts, and a check that they match their source | Both versions behave the same |
| A real project after steps 3 and 6 | What no fixture shows |

`python3 tests/run_all.py` runs each test in its own process, several at a time. The reference has 551 tests.
CI runs `tests/test_install.py` on the oldest and the newest supported Python, which includes every suite from an installed copy,
and `tests/run_all.py --node` on the oldest and the newest supported Node.js. Each job takes two to three minutes on GitHub's runners.

## 7. Mistakes to avoid

Each of these happened in the reference and was fixed later. The step column says where to deal with it from the start.

| What went wrong | Do this instead | Step |
|---|---|---|
| 27 commits with product code were in no lane while the doctor said PASS. People asked in plain words and never typed a command | Treat a plain request as intake, and check the commits, not only the documents | 2 |
| Twenty features were on the main branch while the status said "not started" | Read git as well as the documents | 1 |
| Test-case and release checks passed when they could read no criteria at all | Nothing to read is a FAIL | 1 |
| Two scripts read the same table differently. One unknown row hid the rest of the table | One shared reader | 1 |
| Criterion IDs repeat across features, so another feature's test counted as proof | Accept `003/US-001.2` in tests, and warn when the feature is missing | 2 |
| Two sessions took the same feature number | Look at every branch and worktree before choosing one | 1 |
| The mutation gate passed silently on languages it did not support | Fail until a tool is set or a person accepts it by name | 6 |
| The first small-change lane skipped G2, then failed G3 for not having it | Test each lane from start to end | 2 |
| An author could sign the review of code they wrote by hand | Work out authorship from the commit trailers | 2 |
| Names and commands from the first product stayed in the core | Add the neutrality test with the installer | 3 |
| A command was documented but not shipped | The doctor compares the docs with the files | 1 |

## 8. Ready for version 1.0

- [ ] A project in each supported stack (Node, Python, Go, Rust, JVM) installs, passes the doctor and finishes one fast-lane change.
- [ ] One feature has gone through all five gates in a real project, with strict mode on.
- [ ] No commit with product code in that project is outside a lane.
- [ ] Every Must criterion of that feature traces to a test and a commit.
- [ ] An upgrade from the previous version keeps the project's edited files.
- [ ] Someone who did not build it finished their first feature using only the docs site.
- [ ] The release is tagged, so a project can install a fixed version.

## 9. Decisions

**Decided by the owner, 2026-12-26.** All three are built and merged into `main`.

| # | Question | Decision |
|---|---|---|
| 1 | May someone approve gates in advance ("do it all, don't ask me")? | Only when strict mode is off |
| 4 | May a change that lacks a gate be merged? | Only when strict mode is off. With it on, CI blocks the merge |
| 7 | Is strict mode on or off in a new install? | Off, so an upgrade changes nothing. `/aidlc-adopt` asks |

The older `--strict` flag of `aidlc_gate.py merge` stays, and is a different thing: it also fails on missing test results and
reports, in either mode. In strict mode only a missing gate blocks, and the rest is still listed.

**Still open**

| # | Question | Reference today | Suggested |
|---|---|---|---|
| 2 | Should code outside a lane also be refused before the merge, by the doctor and the commit hook? | Warns; refuses in strict mode, on the branch | Keep that, so there is one switch |
| 3 | Who reviews Tier 3 code when one person holds every role? | That person, for code an agent wrote | Keep it, and ask for an outside reader before G5 |
| 5 | Should the guard allow a script that only reads the gate log? | Refuses it: `python3 check.py .../gates.md` is denied, `cat` is allowed | Allow the framework's own checkers by path |
| 6 | When is a version released? | `VERSION` is 0.1.0, with no tags and a long Unreleased list | Tag after each step of section 5 |
