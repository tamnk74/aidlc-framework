# requirements-brief.md template

Keep the `##` headings: `brief_check.py` looks for them. Replace every `<...>`. A section with nothing
to say keeps its heading and one line saying so. Cite IDs; do not invent anything the inception files
do not hold.

```markdown
# Requirements brief: <feature title> (<NNN>)
Status: Draft
Prepared by: <analyst>, <date>. Signs off: <Product Owner> at G1.

## Problem statement
<Two to four sentences: the problem, who has it, why now, from intent.md and TH-n.>
**Success metric:** <measurable outcome, and how it is measured>

## Users
| Persona | What they need from this | Evidence |
|---|---|---|
| <persona> | <need> | TH-1, SRC-01 |

## Scope
**In:** <capabilities, citing FR IDs>
**Out:** <exclusions, each with its reason or DEC/source>

## Acceptance criteria
### US-001 <title> (Must)
1. US-001.1 Given <context>, when <action>, then <observable result>.
2. US-001.2 Given ..., when ..., then ...

Should / Could: <US-nnn title (priority)>, ...
Non-functional: <NFR-nnn: measurable target>, ...

## Constraints
- **Data classification:** <what the feature reads, shows or stores, and its class>
- **Compliance and project rules:** <duties; the Forbidden or Mandated rules it comes near>
- **Deadline and budget:** <as stated, with the source, or "none stated">
- **Technology:** <constraints stakeholders imposed, with the source>

## Decisions
| ID | Decision | Decided by | Why |
|---|---|---|---|
| DEC-1 | <decision> | <name>, <date> | <reason> |

## Open questions
| ID | Question | Owner | Blocks |
|---|---|---|---|
| OQ-n | <question> | <owner> | <what> |

## Risks
| ID | Risk | Likelihood / impact | Mitigation | Owner |
|---|---|---|---|---|
| RK-01 | <risk> | <l> / <i> | <mitigation> | <owner> |

## Readiness
- Gate pack G1: <PASS / FAIL, with each FAIL or WARN row in one line>
- Traceability: FR → story <x/y>, story → unit <x/y>
- Ambiguity: <n> open questions / <n> requirements = <x>% (target under 10%)
- Detail: requirements.md, user-stories.md, units-of-work.md, gap-analysis.md, validation.md

## Sign-off
<Empty until the Product Owner approves at G1. Then: "Approved by <name> on <date> (gates.md G1)".>
```
