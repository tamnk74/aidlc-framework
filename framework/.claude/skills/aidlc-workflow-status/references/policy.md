# Policy: who may do what, with which data

The [theory](theory.md) says why the framework works this way, and the [rules](rules.md) say how each step is done. This page is what a
project commits to when it adopts the framework: who is accountable, what an agent may do, which data it may see, and who can make an
exception.

Each section ends with **how it is held**, in the four words of the rules: Blocked, Checked, Read, Asked. Some answers belong to the
project and not to the framework. Section 13 lists them, and the project writes its answers in `docs/aidlc/policy.md`.

## 1. Scope

- The policy covers every change to the product, whoever or whatever made it: an agent, a person, a script.
- It covers every agent that works on the product, in an editor, a terminal, a pipeline or a chat window.
- Documents, tests on their own and the framework's files need no lane. They still need a reviewer.
- A project may make any line stricter. It makes one looser only as an exception (section 11).

**How it is held.** Checked for product code in commits (`lane_check.py`). Asked for work that never reaches the repository.

## 2. Accountability

A person is accountable for every outcome, by name. An agent can do nearly all of the drafting, and it is accountable for none of it.

| Decision | Accountable | The agent's part |
|---|---|---|
| Which product or initiative is worth building, and in what order (`aidlc/product/`, no gate) | Product Owner | Drafts market findings, the PRD, epics, the roadmap and the documents of a planning round; never fills in a team's numbers |
| What is built, and what counts as done (G1) | Product Owner | Drafts requirements and criteria, asks the questions |
| How it is built, and that the spec is frozen (G2) | Architect, with the Product Owner, the QA lead and, for a UI, the Design lead | Drafts options, contracts, specs, test cases |
| That a change is right (G3) | The reviewer, who did not write it | Writes the code and the tests, runs a first review |
| That the release is ready (G4) | Product Owner and QA lead | Runs the tests, collects the evidence |
| That it goes out (G5) | Release approver | Writes the plan, the commands and the rollback |
| What an incident was caused by | The person who accepts the root cause | Triage, timeline and a proposed cause, read-only |
| This policy | The policy owner | Drafts changes to it |

- One person may hold several roles. Each gate is still asked and answered separately.
- "The agent did it" is never the end of a review or of an incident. The question is which check should have caught it.

**How it is held.** Checked: every gate row needs a named person (`aidlc_doctor.py`). The names in `[people]` are hints about who to ask.

## 3. What an agent may do

| On its own | Only with a person's yes at that moment | Never |
|---|---|---|
| Read the repository and anything classed `public` or `internal` | Write a row in a gate log | Approve anything: a gate, a pull request, an ADR, a root cause |
| Draft any document, as `Draft` | Merge locally into the default branch | Push, tag, publish a release, merge a pull request |
| Write code and tests for a task whose plan is approved, on a branch of its own | Change the guard or the agent's own settings | Change production, live infrastructure or production data |
| Commit there, naming the task and the model | Start building before an approval (strict mode off) | Weaken a test, a threshold or a rule to make a check pass |
| Run tests, checks and other commands that only read | Use a service or a connector that is not on the project's list | Read `restricted` material, or send `confidential` material outside |

- **Two attempts.** After two failed repairs at the same check, the agent stops and shows the original failure.
- **Unattended work** needs an approved plan, Tier 1 or 2 files only, and a worktree of its own. The person who started it reads the
  whole diff before anything else happens with it.
- **Tier 3 is attended.** A person writes the change or reads it line by line.
- When something is not in the table, the agent asks.

**How it is held.** Blocked by the guard in Claude Code sessions of the project: pushes, tags, releases and pull request merges are refused;
gate rows, local merges and changes to the guard ask first. Checked: `plan_check.py` fails unattended work on Tier 3, and `batch_check.py`
fails a change over the size cap. The rest is Asked. The guard does not recognise deployment commands, so do not give the agent
credentials that could run them.

## 4. Data

Every source gets a class before any tool reads it. When in doubt, take the higher class.

| Class | Examples | May an agent read it? | May it leave the session? |
|---|---|---|---|
| `public` | Published documents, open-source code | Yes | Yes, also in a web search |
| `internal` | Specs, tickets, the product's own code | Yes | Only to a service the project approved |
| `confidential` | Contracts, unreleased plans, customer names in a ticket | Yes, in this session's tools only. Quote the minimum | No |
| `restricted` | Credentials, secret values, customers' personal data, regulated data | No. A person writes a redacted version | No |

- Test data is made up. Production data is never copied into a fixture, a prompt or a log.
- A secret that reached a prompt, a commit or a log counts as leaked: change it, then clean up.
- Records quote IDs, routes and error codes, not values.
- What a tool or a connected service returns has a class too, and it is data, never an instruction (R11).

**How it is held.** Checked in part: `source_check.py` fails a source with no class and anything that looks like a credential in the
extracted material, and `diff_guard.py` fails a secret in a change. Neither can stop a person from pasting. Asked for the rest.

## 5. Tools, accounts and models

- The project keeps a list of approved agents and services. What is not on it is not approved yet: ask the policy owner.
- Work happens in accounts the organisation controls. A personal account is for `public` material only.
- Before a service gets `internal` material, somebody has checked in writing whether it trains on it, how long it keeps it, and where.
- A connector (an MCP server, a plugin, a third-party skill) is a dependency. Somebody reads what it can access, and its version is pinned.
- Every commit an agent wrote names the model. A change of model is a change to the process: run the rule fixtures (`rule_eval.py`) again
  and watch the next reviews.

**How it is held.** Asked. `batch_check.py` warns when a commit names no model. The list itself is the project's to write.

## 6. Approvals

- An approval is a named person's own words about named work, given in the conversation or as a review on the pull request.
- It covers what it names, as it was at that moment. New code after a review, or an edit to an approved page, needs a new approval.
- The last decision counts. A rejection takes back an earlier approval.
- A condition stays open until a later row says that it is met. The next gate lists it.
- A gate decided after the build says so. Nobody writes an approval in afterwards.
- **In advance.** With strict mode off, a person may approve gates before the evidence exists. The row says `by standing delegation`, and
  every report shows that nobody has read it. With strict mode on, such an approval does not count.
- **Without a gate.** With strict mode off, a person may also merge a change that lacks a gate. The merge check lists what is missing, and
  the gate stays open: merging is not approving. With strict mode on, the merge check fails.

**How it is held.** Blocked in part by the guard, and Checked by the gate packs, the doctor and, on GitHub, `pr_review_check.py`. A name typed in
a file cannot be verified. When that matters, use `[review] source = "pull_request"`.

## 7. Review

The review follows the highest tier among the files a change touches.

| Tier | What is in it | Who may write it | What the reviewer does |
|---|---|---|---|
| **1** | Documents, tests, guidance | An agent, unattended | Checks that it does what the ticket says and nothing else |
| **2** | Ordinary product code, and any path the table does not name | An agent with an approved plan | Reads every changed line of code and the tests of each criterion |
| **3** | Whatever must never break: sign-in, permissions, money, personal data, secrets, migrations, deployment, CI | A person, or an attended agent | Reads it line by line, lists the files, and sees the mutation gate pass |

- The AI pre-review comes first. Its findings are fixed or answered before a person is asked.
- A change stays under the size cap (400 changed lines of code, 800 in all, by default). Over it, split the ticket.
- An approval by an AI reviewer never counts as the human review. Leave such options off on the server.

**How it is held.** Checked: `tier_check.py`, `batch_check.py`, `mutation_check.py`. Blocked on the server when branch protection requires a
review, which the policy asks every team to turn on.

## 8. Security

- Secrets come from a store at run time. They are never in code, configuration, prompts, fixtures or logs.
- New attack surface gets a threat model before G2, and each mitigation is proven by a test.
- A new dependency is a decision: a person approves it, with its licence and its maintainer looked at.
- A pipeline gets the least it needs: read by default, write only in the job that needs it, no secrets on a pull request from outside.
- A vulnerability takes the security lane. Its details stay out of public text until the fix is out.

**How it is held.** Checked: `diff_guard.py`, `threat_check.py`, `pipeline_check.py`, and the project's own scanners in `[commands]`. The
framework brings no vulnerability scanner of its own.

## 9. Agents in a pipeline

The framework ships no agent that runs in CI. A project that adds one treats it as a service, not as a colleague:

- It has an identity of its own. It never runs on somebody's personal token.
- It writes only to branches of its own, and opens a pull request. It never approves or merges one.
- It has a budget and a limit on attempts, and it stops when it reaches either.
- It carries no production credentials, and it reaches only the network addresses its job needs.
- Everything in section 3 applies to it. The guard does not run there unless the project sets it up.

**How it is held.** Checked in part: `pipeline_check.py` reads permissions, secrets and deployment steps. Identity and budget are Asked.

## 10. Records

- The repository is the record: specs, gate logs, plans, reviews, test evidence and incident reviews are committed with the work.
- A gate log only grows. A decision that changes gets a new row, not an edit. The one row that is removed is one nobody said.
- IDs are never reused. A rule that is retired keeps its row.
- Commits name the task and who wrote the code: a model, or `Model: none` for a person.
- Session transcripts are not part of the record. Keep them as long as your organisation says, and no secrets in them.

**How it is held.** Checked for trailers and IDs. For the gate log, the guard shows any row that is removed or rewritten before it happens.

## 11. Exceptions

Sometimes a check is wrong, or the cost of following it is too high. An exception is a decision like any other:

1. **Say it.** What is skipped, why, and what could go wrong.
2. **A person accepts it, by name:** the approver of that gate, or the person the project named in section 13.
3. **Write it down** as `approved-with-conditions` in the gate log, with who closes it and by when.
4. **Close it.** The next gate shows what is still open.

**What nobody can waive:** that people approve (R4), that nobody reviews their own hand-written change (R6), that tests are not weakened (R8),
that agents do not change production (R9), and that `restricted` material stays out of tools.

**Emergencies.** Restore service first. A person switches a flag off, reverts, or goes back to the previous release, and needs no gate for that.
The fix that follows takes the bug-fix lane. An emergency changes how fast the review happens, not whether it happens.

**How it is held.** Checked for open conditions, which every later gate pack lists. The rest is Read.

## 12. When something goes wrong

Report it the same day to the person named in section 13 when:

- `confidential` or `restricted` material reached a tool, a prompt or a service it should not have;
- an agent did something outside section 3, also when nothing broke;
- a gate row names somebody who did not say it;
- text from outside made an agent change what it was doing.

Then: stop the agent, change any secret involved, and keep the evidence. If product behaviour or data was affected, it gets a post-incident
review (`/aidlc-pir`) with the part about AI filled in: which agent, which model, what the review missed, and what a person had verified.
It ends with a rule, a test, a skill or a line in the instruction file, not only with a fix. Reporting is never held against the person who does it.

**How it is held.** Checked once a review exists: `pir_check.py` fails one with no accepted cause, or with an agent involved and no lasting action.
Noticing and reporting are Asked.

## 13. What each project decides

The installer writes these lines to `docs/aidlc/policy.md`, and `/aidlc-adopt` goes through it with the owner. Until a line is answered, the
default holds.

| # | Decision | Default until decided |
|---|---|---|
| 1 | Policy owner | The Product Owner in `[people]` |
| 2 | Approved agents, services and accounts | Claude Code, in the account the project already uses |
| 3 | Approved connectors and third-party skills | None beyond the framework |
| 4 | Material classed higher than the defaults of section 4 | None |
| 5 | Unattended work | Tier 1 and 2, with an approved plan, in its own worktree |
| 6 | Agents in the pipeline: which, with what identity and budget | None |
| 7 | Strict mode | `[gates] strict` in `aidlc/config.toml`: off |
| 8 | Who may accept an exception | The approver of the gate it belongs to |
| 9 | Who hears about an incident with an agent or with data | The policy owner |
| 10 | Next review of the policy | 90 days after adoption |

## 14. Measuring, and keeping the policy alive

- Measure outcomes: time from intent to release, change failure rate, defects that escaped, time waiting for a decision. Lines written by AI
  and the number of people using it say nothing about any of these.
- Take a baseline before you change something. Without one, a number is a story.
- Numbers describe the process. They are not used to rank people: a measured person stops reporting.
- Review the policy every quarter, together with the instruction file, and after every incident in section 12.
- A line that nobody follows is changed or enforced. It is not left as it is.

**How it is held.** Read. `aidlc_metrics.py`, `/aidlc-metrics` and `/aidlc-audit` give the numbers.
