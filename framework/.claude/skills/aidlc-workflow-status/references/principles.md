# Principles: what stays true whatever the change

The [theory](theory.md) argues why the framework works this way. This page states the principles that follow, so that you can hold a
decision against them. The [rules](rules.md) turn them into what to do, and the [policy](policy.md) into who may do it.

There are two sets. The **five core principles** describe the approach: how an AI-driven lifecycle behaves. The **six working
principles** are what this framework commits to when it applies them.

## The five core principles

| Principle | In one line | It does not mean |
|---|---|---|
| **Iterative** | Work goes round in short loops, and each loop can change the next | Deciding the same thing again every day |
| **Composable** | Take the phases, checks and roles the change needs, and no more | Skipping a gate |
| **Context-aware** | An agent works from what the project knows, not from what it guesses | Putting everything into every prompt |
| **AI-augmented** | Agents add speed and breadth, and people keep the judgment | Handing over responsibility |
| **Non-linear** | Phases overlap, run side by side and are entered again | Having no order at all |

### Iterative

- **Why:** no first draft is right, and an agent makes drafts cheap. A short loop finds a wrong idea while it is still a sentence.
- **Here:** work is sized in bolts of hours to days, each gate sends findings back as files, and Curate feeds the next intent.
- **Watch for:** loops that never close. Open questions and change requests that only grow mean nobody is deciding.

### Composable

- **Why:** the same ceremony for a typo and for a payment flow is wrong for both, and process people resent gets walked around.
- **Here:** the lanes (rulebook, section 9) pick how much process, the risk tier how deep a review. Skills can be asked for one at a
  time, and the [capability matrix](capabilities.md) shows which exist.
- **Watch for:** a big change cut into small pages to get the lighter lane. That is the same risk with less review.

### Context-aware

- **Why:** an agent fills a gap with something plausible. What it was not told, it invents, and it sounds just as sure.
- **Here:** specs, decisions and lessons live in the repository, facts about the system are generated from the code, and a skill loads
  what came before it drafts.
- **Watch for:** stale context. A confident answer from an old document is worse than no answer.

### AI-augmented

- **Why:** drafting and checking scale with compute; answering for an outcome does not.
- **Here:** an agent drafts, a script or a fresh reader checks, a named person decides ([theory](theory.md), section 2).
- **Watch for:** approval turning into a reflex. Then the work is not augmented, only unread.

### Non-linear

- **Why:** real work discovers things late. A method that cannot go back gets its documents bypassed.
- **Here:** one feature can be in Ideate while another is in Develop, the design and test tracks run side by side, and a change request
  reopens a frozen spec. What stays in order is one piece of work at its gates: code follows G2, and release follows G4 and G5.
- **Watch for:** going back without carrying a file. A change made only in a conversation is a change nobody can check.

## The six working principles

Each is quoted as the [rulebook](framework.md) words it in section 1.

### Spec first, code second

> No production code without a task that traces to a validated story. Spikes are the only exception, and they produce a decision, not shipped code.

- **Why:** a wrong assumption costs a line in a spec and a rewrite in code.
- **Held by:** Checked. `lane_check.py` lists commits in no lane, and in strict mode they fail.
- **Broken when:** code is built from a chat message and the spec is written to match it afterwards.

### AI proposes, people decide

> Skills draft and check. Humans approve every gate. The AI never marks a document `Validated`, an ADR `accepted`, or a gate `approved` on its own.

- **Why:** someone has to be able to say why, and to say no.
- **Held by:** Blocked in part: the guard asks before a gate row is written and refuses it to sub-agents. Checked: each row names a person.
- **Broken when:** "looks good, go on" is recorded as an approval of something nobody opened.

### One ID thread from intent to production

> Each artifact cites the IDs above it (section 5). Scripts check the links, so coverage is a fact, not a feeling.

- **Why:** without the links nobody can say what a change affects, or whether a criterion was ever tested.
- **Held by:** Checked, by the traceability checks of each phase.
- **Broken when:** a test or a task cites no ID, or cites one that no longer says what it did.

### Context lives in the repo

> `aidlc/specs/` is the context store: one folder per feature (`NNN-slug/`) plus `system/` for what is true across features. `aidlc/knowledge/` is the knowledge hub: how the whole system works today, with a guide per role and facts generated from the code. A new session, a new person or a fresh sub-agent can pick up the work by reading them.

- **Why:** sessions end, people move on and models change. Files stay, and they are reviewed like code.
- **Held by:** Checked for links and generated facts; Asked for writing down what was said.
- **Broken when:** the next role has to ask what was meant.

### Small loops

> Work is sized in bolts (hours to days). Phases can overlap and repeat (section 9).

- **Why:** a small change can be read, tested and undone. A large one is approved on trust.
- **Held by:** Checked. `batch_check.py` fails a change over the size cap.
- **Broken when:** one ticket becomes the whole feature.

### Questions, not guesses

> Unknowns become questions with an owner. Defaults are labelled as assumptions.

- **Why:** a labelled assumption can be struck. A silent one is found in production.
- **Held by:** Asked while drafting; Checked before G1 for open questions and gaps.
- **Broken when:** a draft reads as certain about something no source says.

## When two principles pull apart

| The pull | Settle it by |
|---|---|
| Composable against spec first: "this is too small for a spec" | Use the fast lane: the spec is one page, not zero |
| Iterative against frozen spec: "we learned something" | Change it, through a change request with its impact shown |
| Context-aware against data policy: "the agent needs the real data" | The [policy](policy.md) wins. Give it the shape of the data, not the data |
| AI-augmented against speed: "approvals slow us down" | Ask less often, not less carefully: a run keeps its questions for a round |

## Mistakes that break them

| Mistake | Principle it breaks | Do instead |
|---|---|---|
| Merging what an agent wrote without reading it | AI proposes, people decide | Review by tier; Tier 3 line by line |
| Starting to code before requirements and design are agreed | Spec first | Take the lane at intake, even the small one |
| Sending confidential code or data to a service nobody approved | The policy behind AI-augmented | Keep the approved list, and check it |
| Running security scans only when there is time | Small loops, checked | Make them part of the baseline command |
| Writing context once and never again | Context-aware | Fold each release into the knowledge hub |
| Rolling out to every team before one feature has gone all the way | Iterative | Pilot, look at the numbers, then widen |

## Where they come from

The names of the five core principles follow the [AI-DLC Reference Guide](https://aidlc.info/AI-DLC-REFERENCE.html) of aidlc.info.
The explanations, the limits and the working principles are our own. We make no claim about how much faster a team gets: measure it
against your own baseline ([maturity](maturity.md)).
