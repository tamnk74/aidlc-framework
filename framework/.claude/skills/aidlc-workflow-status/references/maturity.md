# Maturity model: how far the way of working has got

The [theory](theory.md) says why the framework works this way, and the [rules](rules.md) say how each step is done. This page answers a
different question: **how far has this team got, and what should it change next?**

It measures how well AI is built into the work, not how much of it is used. Installing the framework does not raise a level. Using it,
and being able to show that, does.

## 1. The five levels

| Level | Name | The way of working | What AI does | What people do |
|---|---|---|---|---|
| **L1** | **Ad-hoc & Reactive** | Unwritten, manual, hard to predict | Little, or each person on their own | Decide from personal experience |
| **L2** | **Initially Managed** | Basic steps and tools, AI help in separate places | Speeds up single tasks | Do most of the work and nearly all the deciding |
| **L3** | **Defined & Standardized** | One lifecycle for every change, with AI help and governance | Drafts and checks in every phase | Lead design and every critical decision |
| **L4** | **Managed & Intelligent** | Measured, and corrected before it goes wrong | Works through most of the workflow | Govern, handle exceptions, decide at the gates |
| **L5** | **Optimized & Autonomous** | Improves itself from what it sees | Proposes what to build and carries approved work between gates | Set direction, judge ethics and risk, decide at the gates |

**Autonomy never includes the gates.** At every level a named person approves G1 to G5, and an agent never approves, pushes or deploys
(R4, R9 and the [policy](policy.md)). A higher level means an agent does more between two decisions, and the evidence at each one is
better.

## 2. What is assessed

| Dimension | The question |
|---|---|
| **Process** | How well are the steps defined, followed and improved? |
| **People** | Do they have the skills, the roles and the habit of working together? |
| **Technology** | What do the tools, platforms and automation hold without anyone remembering to? |
| **Data & Intelligence** | Is what the work needs to know, and what it shows, written down, correct and used? |

## 3. How to assess

1. **Assess one project**, not a company. Two teams in one company often stand at different levels.
2. **Answer yes or no** to each line below, over the last 12 weeks. A yes names its evidence. No evidence is a no.
3. **A dimension is at the highest level** where all its lines hold, and all the lines below it.
4. **The project is at its lowest dimension.** Do not average: strong tools do not make up for decisions nobody makes.
5. **Do not skip a level.** Predicting defects from numbers nobody trusts gives confident, wrong answers.

Everyone starts at L1, which has no lines to meet.

## 4. The levels in detail

### L1: Ad-hoc & Reactive

- **You see:** steps that live in people's heads, little or no automation, tools and data that do not meet, problems handled when they
  arrive, and no one able to say what an agent did.
- **You can expect:** delivery that is hard to predict, rework, and growth that stops at the people who know things.
- **Move up:** write down what "done" means; review every change before it merges; decide which AI tools are approved and what may be
  sent to them.

### L2: Initially Managed

| Dimension | Holds when | Evidence |
|---|---|---|
| Process | A definition of done and a review step are written, and changes follow them | The document; merged changes with a reviewer |
| People | People use approved AI tools for named tasks, and one person answers for each change | Commit and pull request authors |
| Technology | The approved tools are listed, and at least the main tests run without a person starting them | The list; the CI history |
| Data & Intelligence | What may and may not be sent to an AI tool is written down | `docs/aidlc/policy.md`, or your own rule |

- **You see:** AI as a productivity tool, automation in pockets, governance project by project.
- **You can expect:** some speed, and results that vary with who did the work.
- **The trap:** faster writing with unchanged checking. Review queues grow and reviews get shallow.
- **Move up:** install the framework, adopt it (`/aidlc-adopt`), and take one real feature through all five phases. Then make lanes the
  only way in, for every change.

### L3: Defined & Standardized

| Dimension | Holds when | Evidence |
|---|---|---|
| Process | Every product change is in a lane and passes its gates, with no commit left outside | `lane_check.py --merged`; `aidlc_gate.py all --root NNN` |
| People | Roles are named, the reviewer did not write the change, and design choices are a person's | `gates.md`; the decisions record |
| Technology | CI runs the tests and the framework's checks, and branch protection requires them | CI settings; `aidlc_doctor.py` |
| Data & Intelligence | Specs and decisions are in the repository; the instruction file is current; risk tiers and policy lines are decided | `instruction_check.py`; `adopt_scan.py`; `docs/aidlc/risk-tiers.md` |

- **You see:** one lifecycle, AI-assisted analysis, coding and testing, reusable patterns, and lessons written where the next session
  reads them.
- **You can expect:** steadier quality, less rework, and an answer to "who decided this?".
- **The trap:** gates that pass faster than anyone could read the evidence. The paperwork is at L3 and the deciding is at L1.
- **Move up:** take a baseline (delivery measures, escaped defects, cost) before changing anything else; read it on a schedule; turn
  each escaped defect into a test or a review rule.

### L4: Managed & Intelligent

| Dimension | Holds when | Evidence |
|---|---|---|
| Process | Measures are reviewed on a schedule, each review ends in owned actions, and escaped defects become rules or tests | `curate_dashboard.py`; `learn_metrics.py`; retrospective actions |
| People | Roles work from the same numbers, and actions get closed. Conditions and rejections happen at gates | `gates.md`; the action list |
| Technology | Depth of review follows the risk tier; critical modules pass mutation testing; releases have a rehearsed rollback; service levels alert to a runbook; strict mode is on | `mutation_check.py`; `rollback_rehearse.py`; `observability.md`; `aidlc_config.py strict` |
| Data & Intelligence | Deployment frequency, change failure rate, escaped defects, cycle time and AI cost are known against a baseline | `delivery_metrics.py`; `aidlc_metrics.py`; `audit.py report` |

- **You see:** planning, design and delivery driven by AI and data, risks raised before they land, feedback reaching the backlog.
- **You can expect:** more reliable releases, shorter time to market and cost you can explain.
- **The trap:** a target on a number. A coverage or frequency figure that people are judged by stops describing the work.
- **Move up:** let production signals propose the next intent; widen unattended work one class at a time, only where the numbers stayed
  good.

### L5: Optimized & Autonomous

| Dimension | Holds when | Evidence |
|---|---|---|
| Process | Signals from use and production propose intents and fixes without being asked, and each improvement is measured for its effect | The backlog with its sources; before and after figures |
| People | Most of people's time goes on outcomes, risk, ethics and new ideas, and every gate still has a person who can say no | Where the hours go; rejections and conditions |
| Technology | Agents carry approved, low-risk work from spec to review unattended; the platform recovers from known failures within limits people set | Unattended changes and their failure rate; recovery records |
| Data & Intelligence | Each change is tied to the outcome it was meant to move, and predictions are checked against what happened | Outcome measures per feature; prediction hit rate |

- **You see:** systems that tune and repair themselves within set limits, and a closed loop from production back to intent.
- **You can expect:** compounding gains, if the earlier levels hold. Few teams are here, so treat it as a direction.
- **The trap:** autonomy that grows while nobody reads. Narrow it again when change failure or escaped defects rise.
- **A limit that stays:** recovery is the platform's, built and approved by people. An agent changes nothing in production.

## 5. What the framework gives, and what it does not

| Level | The framework gives | You bring |
|---|---|---|
| L2 | A starting policy, a definition of done, review and test skills | The decision to use them; approved tools |
| L3 | Lanes, gates, the checkers, the guard, CI workflow, risk tiers, the context store and knowledge hub | Named people who read the evidence; branch protection |
| L4 | Metrics and delivery measures, the Curate dashboard, the learn loop, the audit of AI cost, the mutation gate, observability and rollback skills | A baseline period, a monitoring stack, deployment data, a review rhythm |
| L5 | Unattended work on Tier 1 and 2 tickets, and feedback into the backlog | Nearly everything else: prediction, automatic recovery, outcome measurement |

The framework does not predict quality or risk from data, does not coordinate several teams, and does not heal a running system.
The [capability matrix](capabilities.md) shows the same thing area by area: which skill covers what, and which parts stay yours.

## 6. What helps at every level

| Enabler | What it means | Where the framework touches it |
|---|---|---|
| Leadership and vision | Someone says why, and pays for the time learning takes | The product skills record the why; the rest is yours |
| Collaboration and learning | People share what failed without blame | Retrospectives, post-incident reviews, the learn loop |
| Data and knowledge management | What is known is written where it can be found and kept true | The context store, the knowledge hub, living docs |
| Platform and tool upkeep | Pipelines, tools and models are maintained like a product | Pipeline and instruction reviews, the framework's doctor |
| Security, ethics and responsible AI | Harm is considered before release, not after | Policy, data classes, threat model, security controls per phase |
| Feedback and improvement | Every cycle changes something | Curate, and the improvement backlog |

## 7. Principles

- **Outcomes, not activity.** Count what reached users and held up, not prompts, lines or commits.
- **People stay in control.** AI drafts and carries out; people decide and answer for it.
- **Keep moving.** Assess again each quarter. A level can be lost.
- **Build responsibly.** Security, privacy and compliance are part of done at every level.
- **Fit the context.** A prototype does not need L4. Choose the level the risk calls for, and say so.

## 8. Record the result

Keep one file per project, `docs/aidlc/maturity.md`, and add a row for each assessment:

| Date | Process | People | Technology | Data & Intelligence | Level | Target and date | Assessed by |
|---|---|---|---|---|---|---|---|
| YYYY-MM-DD | L3 | L3 | L2 | L2 | L2 | L3 by YYYY-MM-DD | names |

Under the table, list the evidence for each yes and at most three actions toward the next level, each with an owner. A self-assessment
is a tool for choosing what to fix, not a score to report upward.

## 9. Where it comes from

Five levels of growing maturity are a long-standing idea, and two public AI-DLC guides apply it to this subject: the
[maturity page of aidlc.info](https://aidlc.info/maturity.html) and the [AIDLC.guru maturity model](https://aidlc.guru/maturity-model/).
The criteria, the evidence and the assessment rules here are our own, tied to what this framework's files and scripts can show.
