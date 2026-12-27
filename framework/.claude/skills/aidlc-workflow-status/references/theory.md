# Theory: why the framework works this way

The [rulebook](framework.md) says what to do. This page says why, so that you can judge a case the rulebook does not cover.
Three pages build on it: the [principles](principles.md) (what stays true whatever the change), the [policy](policy.md) (who may do what,
with which data) and the [rules](rules.md) (R1-R12 in detail).

## 1. The problem

An agent can write a working change in minutes. Knowing whether it is the right change, and whether it is safe, still takes a
person's attention. So the slow part of the work has moved: from writing code to deciding what is wanted and checking what was made.

Add agents to a process built for people who type, and three things break:

- **Intent gets lost.** What was asked for, and why, stays in a chat that nobody can read later.
- **Checking is outrun.** More changes arrive than people can read. Approval turns into a reflex.
- **Nobody answers for the result.** The agent cannot, and the person who merged never decided anything.

The whole framework follows from one idea: **a person's attention is the scarce resource. Spend it on decisions, and let files and
scripts carry everything else.**

## 2. The model: draft, check, decide

Every step has three parts, done by three different actors.

| Actor | Does | Cannot |
|---|---|---|
| **An agent drafts** | Writes the first version of nearly everything: requirements, designs, tests, code, release notes | Answer for the result, or approve it |
| **A check verifies** | A script gives the same answer every time; a fresh reader, who did not write the draft, looks for what is missing | Say whether this was the right thing to build |
| **A person decides** | Reads the evidence and answers in their own words, by name | Be replaced by a good result from a check |

Use it as a test. When an agent judges its own work, or a person does by hand what a script could do, the step is in the wrong
place. When nobody can say which of the three is acting, the step is not defined yet.

One round of this is a loop: an intent becomes a spec, the spec becomes code, the code produces evidence, a person decides on the
evidence, and what was learned goes into the next intent.

## 3. The spec is the contract

The spec is written, checked and frozen before the code. The code is then checked against the spec, never the other way round.

**Why before.** A page of requirements is quicker to read and cheaper to change than the code that would follow from it. A wrong
assumption costs one line at G1, a redesign at G2, and a rewrite after that.

**Why frozen.** A spec that changes to match the code proves nothing. Freezing it at G2 gives the tests something fixed to test, and
gives several agents the same thing to build. Frozen does not mean finished: a change request (R3) can change anything, with its
impact shown first.

**What makes a spec good enough to build from:**

| Property | Test |
|---|---|
| Testable | Each criterion says Given, When, Then, and names something you can observe |
| Traceable | Each criterion has an ID, and the design, tests and code that serve it cite that ID |
| Owned | One role may change it; everyone else asks (R2) |
| Complete | Someone who was not in the conversation can build from it without asking a question |

The last one is why hand-offs are files. If the next role has to ask, the hand-off is not done.

## 4. What makes evidence worth trusting

A green check is only useful when it could have been red. The framework holds its own checks to five tests:

1. **It does not come from the author's word.** A script's exit code, or a reader with no knowledge of how the work was done.
2. **It could have failed.** A test is seen to fail before the code exists. On critical modules, mutation testing changes the code
   on purpose to see whether a test notices. A check with nothing to read fails; it does not pass.
3. **It belongs to the thing it judges.** An approval of a fast-lane page carries the page's fingerprint, and a review on GitHub
   counts only for the code as it is now. A test result older than a change request no longer proves the changed spec.
4. **It leaves a record.** The result is in the repository, next to what it proves.
5. **It admits its limits.** What a script cannot judge is marked MANUAL, and what it skipped says why.

**A PASS is evidence, not an approval.** A full table of PASS means the work is ready to be decided on.

## 5. How strongly a rule holds

Not every rule is held the same way, and pretending otherwise is a risk in itself. These four words have the same meaning in the
policy and the rules:

| Level | What it means | What gets past it |
|---|---|---|
| **Blocked** | A hook or the server refuses the action | Another tool, a script the hook cannot see into, or an administrator |
| **Checked** | A script fails and says why; the gate and CI show it | A person who goes on anyway, and is on record for it |
| **Read** | A person or a fresh-context reviewer looks for it | A tired or rushed reader |
| **Asked** | The instructions say so | An agent under pressure, a long session, a session started elsewhere |

Three things follow:

- **A rule that is only asked for is a request.** When breaking it would hurt, move it up a level.
- **The strongest controls are on the server.** Branch protection cannot be talked around; an instruction file can.
- **Never describe a control as stronger than it is.** The [rules](rules.md) page gives the real level of each one.

## 6. Effort follows risk

The same care for every change is wrong twice: too slow for a line of copy, too thin for a login. So effort depends on what a
change could break.

| Question | Decided by | Effect |
|---|---|---|
| How much process? | The **lane** (rulebook, section 9) | One page for a small change, five phases for a feature |
| How deep a review? | The **risk tier** of the paths it touches (`docs/aidlc/risk-tiers.md`) | A quick read, every line of code, or line by line with mutation testing |
| How much freedom for the agent? | The tier again | Unattended work only on Tier 1 and 2 |
| How hard do the gates hold? | **Strict mode** (rulebook, section 3) | Missing approvals are reported, or they stop the merge |

Two things never shrink with the size of the change: somebody named decides, and what they decided is written down. Splitting a big
change into small pages to get the lighter lane is the same risk with less review.

## 7. Five phases, five questions

A phase is a question that has to be settled before the next one makes sense. It ends at a gate, where a person says it is settled.

### Analyze: what problem are we solving, and for whom?

- **Settles:** the requirements, the criteria that define done, what is out of scope, and who owns each risk.
- **Agents are good at** reading a lot of material, quoting where each requirement comes from, and listing questions nobody asked.
- **Look closely at** anything no source supports. An agent fills a gap with something plausible, and it reads like the rest.
- **When it is skipped,** the team builds the first interpretation, and learns that it was wrong from the finished feature.
- **Ends at G1.** Hands on the signed Requirements Brief.

### Ideate: how will we solve it?

- **Settles:** the decisions with their rejected options, the contracts, the threats, the test cases, and one spec per unit of work.
- **Agents are good at** laying out options, writing contracts, and arguing against the favourite when they start fresh.
- **Look closely at** trade-offs that depend on things the agent was never told: cost, the team's skills, what is coming next.
- **When it is skipped,** each agent chooses its own design, and the parts do not fit.
- **Ends at G2,** where the spec freezes. Hands on specs an agent can build from without a conversation.

### Develop: does the code meet the criteria?

- **Settles:** one ticket at a time, that the change does what its criteria say and nothing else.
- **Agents are good at** writing a test from a criterion, making it pass, and small changes with a clear target.
- **Look closely at** tests that would pass whatever the code did, code nobody asked for, and errors swallowed to look clean.
- **When its review is skipped,** the first reader of the code is whoever handles the incident.
- **Ends at G3,** once per change. Hands on a reviewed change that can be reverted on its own.

### Launch: is the whole release safe to ship?

- **Settles:** that the parts work together, that the release can be undone, and that someone accepts what is still open.
- **Agents are good at** running every test, collecting evidence, and writing release notes and rollback steps.
- **Look closely at** what only shows up when the parts meet: data changes, load, a rollback nobody has rehearsed.
- **When it is skipped,** every change was fine and the release is not.
- **Ends at G4** (ready) **and G5** (go). Hands on a running release and a way back.

### Curate: what did production teach us?

- **Settles:** the cause of what went wrong, and what will stop it from happening again.
- **Agents are good at** reading logs, building a timeline, and matching a failure to a commit.
- **Look closely at** a root cause that sounds finished. The agent proposes one; a person accepts it.
- **When it is skipped,** the same kind of defect comes back, because no agent remembers the last one.
- **Ends with a lasting change:** a rule, a test, a skill or a line in the instruction file. Hands on the next intent.

## 8. A loop, not a waterfall

The phases describe the state of a piece of work, not a month in a calendar. On any day one feature is in Analyze, three tickets are
in Develop, and a release is in Launch. The size differs too: Analyze and Ideate work per feature, Develop per ticket, Launch per
release, and Curate never stops.

Going back is part of the method. It follows three rules: it carries a file, it goes to whoever owns the decision, and it is counted.

| Found in | What was found | Goes to | Carried by |
|---|---|---|---|
| Ideate | A requirement is unclear, or two disagree | Product Owner | An open question (`OQ-n`) in the requirements |
| Develop | A criterion or contract cannot be built as written | Product Owner, and the Architect for a contract | A change request (`CR-nnn`) |
| Develop | A test looks wrong | QA, or the Product Owner for the criterion | A question; the test stays as it is (R8) |
| Launch | The release fails a case | Developer | A defect (`DEF-nnnn`) |
| Launch | It works, but no test proved it | QA and the Developer | A new test that stays in the suite |
| Curate | An incident, or a kind of defect that escaped | Every later agent, and the backlog | A review rule (`LR-n`), an action (`RA-n`), a backlog item |

A rising count is a signal about the phase before. Many change requests after G2 point at Analyze. Many defects at Launch point at
the tests written in Develop. `aidlc_metrics.py` counts open questions, change requests and defects for each feature.

## 9. Five pillars that every phase needs

The phases say when. The pillars say what has to be true all the time. The rulebook (section 8) lists how each is built.

| Pillar | The question it answers | Without it |
|---|---|---|
| **Governance** | Who decided this, and were they allowed to? | Approvals nobody remembers giving |
| **Context** | What does an agent need to know, and where is it written? | Each session starts from zero and guesses |
| **Evaluation** | How do we know it is right? | Work that looks finished |
| **Automation** | What should a person never have to do by hand? | Checks that are skipped on a busy day |
| **Observability** | What is really happening, in the product and in the process? | The same surprise twice |

Context is the one that grows in value. Models are replaced; specs, decisions, review rules and tests stay.

## 10. Fast or strict

People sometimes want to be asked less: "do it all, don't ask me". That changes who is asked. It does not change what is written: the
spec, the tests and the evidence are the same.

- **Strict mode off** (the default) allows an approval in advance and a merge that lacks a gate, and shows both in every report. It
  suits one person, a prototype, or a team still learning the method.
- **Strict mode on** accepts neither. It suits a team, a product with users, or anything with Tier 3 code.

The choice is about how much you want to rely on reading reports. Neither mode lets an agent approve anything.

## 11. What the framework does not claim

- **It does not make the agent right.** It makes mistakes cheaper to find and easier to trace.
- **A complete spec can describe the wrong product.** Scripts check that everything is covered, not that it is worth building.
- **Typed names cannot be verified.** On GitHub, G3 can read a real review. A name in a file is a person's word.
- **The guard is not a sandbox.** It reads the text of a command. Server-side protection is still needed.
- **It costs time up front.** For a throwaway script that is not worth it, and a spike exists for that.
- **One person in every role loses independence.** Fresh-context reviewers help. They are not a second person.

## 12. Signs that it is not working

| Sign | What it usually means | Start here |
|---|---|---|
| Approvals arrive faster than anyone could read the evidence | The gate has become a formality | Read one pack together; make changes smaller |
| Many gates say `by standing delegation` | Nobody is deciding | `aidlc_gate.py all --root NNN`, then consider strict mode |
| Commits in no lane | Work starts from chat, not from intake | `lane_check.py`, the commit check |
| High coverage, and defects still escape | The tests run the code and assert little | The mutation gate; look at the red runs |
| Change requests climb after G2 | Requirements were signed with open questions | The question rounds in Analyze |
| The same kind of defect returns | Lessons stay in the post-incident review | `/aidlc-learn`, then `learn_metrics.py` |
| The instruction file names things that no longer exist | Nobody owns it | `/aidlc-instructions review` |
| Features are quick to build and slow to merge | Review is the bottleneck, and tickets are too big | The size cap, thinner tickets |

## 13. How it compares, and where it comes from

| Way of working | Who writes | How it is checked | As the volume grows |
|---|---|---|---|
| People write everything | People | People read the changes | Speed is limited by typing and reading |
| Agents write, nobody checks | Agents | It seems to work | Fast, until a defect nobody can explain |
| Agents write, people read every line | Agents | The old review process | Review queues grow, and reviews get shallow |
| This framework | Agents draft | Checks verify, and a named person decides | Review effort follows the risk |

### Next to the life cycle before it

AI-DLC does not replace Agile or DevOps. It changes what takes the time, and a team can move to it one feature at a time.

| | Traditional SDLC or Agile | AI-DLC, as this framework does it |
|---|---|---|
| **Shape** | Stages, or sprints of weeks | Loops of hours to days, inside five phases |
| **Planning** | People gather and write the requirements | Agents draft from sources; people strike, add and sign |
| **The developer's work** | Writing the code | Deciding, directing and reviewing |
| **Code** | Written by people | Drafted by agents, answered for by people |
| **Testing** | Often after the build | Cases from criteria before the code |
| **Release** | Manual or scheduled | A rehearsed plan that a person approves and carries out |
| **Governance** | Periodic reviews | A check and a named decision on every change |
| **Knowledge** | In people, tickets and chat | In the repository, next to the code |

What does not change: somebody still has to know what is worth building.

The structure follows two public guides: the [AI-DLC framework](https://aidlc.info/framework.html), for the five pillars and the human
checkpoints, and [AIDLC.guru](https://aidlc.guru/), whose phase names match the ones used here. The first guide calls the phases Intend,
Structure, Develop, Launch and Continuously Evolve. The comparison above takes its points from that guide's
[reference](https://aidlc.info/AI-DLC-REFERENCE.html). This text is our own. What this framework adds is a spec that freezes, change
control after the freeze, one ID thread from intent to production, a gate log in the repository, lanes, and scripts that check all of it.
