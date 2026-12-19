# Plan: T-nnn <ticket title>
Status: Draft
Ticket: `construction/tickets/T-nnn.md`

<!-- Written by the agent after reading the repo, approved by a person BEFORE any code is written.
     Short: a plan is read in five minutes. plan_check.py checks it. -->

## Approach

<!-- Three to six sentences: what changes, in which order, following which existing pattern
     (name the file it copies). -->

## Files

<!-- Every file the change will touch. Tier from docs/aidlc/risk-tiers.md. A file not here and not in
     the ticket is scope creep: it fails the check after the diff. -->

| File | Action | Tier | Why |
|---|---|---|---|
| `src/server/kube/example.ts` | change | 2 | ... |
| `src/server/kube/example.test.ts` | change | 1 | US-001.1 |

## Interfaces

<!-- Functions, route handlers, input schemas, shared types and error codes added or changed, with their
     signatures. "None." when the ticket changes none. -->

## Migrations

<!-- A stored file or schema whose shape changes, a renamed flag, a README option: what reads the old shape
     after the change. "None." when there is none. -->

## Test surface

<!-- One row per criterion of the ticket, at the level the ticket names. These tests are written first
     and must fail before the implementation exists (test_first.py record-red). -->

| Criterion | Level | Test file | Test name | Fails first because |
|---|---|---|---|---|
| US-001.1 | unit | `src/server/kube/example.test.ts` | `US-001.1 restarts the deployment` | the function does not exist |

## Blast radius

<!-- What else could break: callers, routes, views, the read-only and production paths, the
     running instance. Name what is NOT touched too. -->

## Rollback

<!-- From the ticket, plus anything the plan adds. -->

## Agent and lane

- Agent: <model id, e.g. claude-opus-5-5> in <Claude Code, attended | aidlc-coder-agent in a worktree, unattended>
- Workspace: <branch feat/... | worktree path>
- Task source: <the command that started it, e.g. /aidlc-build 001 T-003>

## Approval

<!-- A person writes or says this; the agent records it only after hearing it (R4).
     Approved by: <name> on <YYYY-MM-DD> -->
