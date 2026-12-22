# Reviewer checklist by risk tier

The review of a change is held to the HIGHEST tier among its changed files (`docs/aidlc/risk-tiers.md`;
a file that matches no row is Tier 2). The tiers add up: a Tier 3 review does every Tier 1 and Tier 2
item too. `tier_check.py --review` reads the items under each `## Tier n` heading below and checks that
the review record ticks every one that applies. Keep each item on one line, starting `- [ ]`.

## Tier 1

- [ ] The AI pre-review (`aidlc-code-review` with `aidlc-reviewer-agent`) ran, and each finding is fixed or answered
- [ ] The change does what its ticket says and nothing else; the PR links the ticket and the plan
- [ ] The project's baseline check passes; no test was weakened, skipped or deleted (R8)
- [ ] Copy is plain, specific English that says what happened and what to do next

## Tier 2

- [ ] I read every changed line of non-test code
- [ ] Each acceptance criterion has a test at the level the ticket names, and I read those tests
- [ ] Every new or changed route validates input at the boundary and is authenticated
- [ ] Errors carry a stable code from the project's error catalogue; no stack trace or internal detail reaches the user
- [ ] Read-only mode (if the project has one) still blocks every write this change can reach
- [ ] README updated when a user-visible option, view or safety rule changed
- [ ] I ran it in the app when the UI or a route changed, and say what I saw under Verified by hand

## Tier 3

- [ ] I read every changed line of every Tier 3 file, line by line, and list each file under Line by line
- [ ] Every write goes through the project's write and delete guards (named in its CLAUDE.md Mandated rules)
- [ ] Production targets get no new change beyond those the README lists, each behind a warning and the confirmation the project requires
- [ ] The required confirmation (for example a typed name) is validated on the server for every change
- [ ] No secret value reaches the UI, an API response, a log or an error
- [ ] Configuration the project forbids writing is never written; network exposure defaults stay as the project's Forbidden rules say
- [ ] The threat model rows (TM-nnn) this change mitigates are proven by a test
- [ ] The mutation gate passed on every critical module this change touches (`mutation_check.py`)
