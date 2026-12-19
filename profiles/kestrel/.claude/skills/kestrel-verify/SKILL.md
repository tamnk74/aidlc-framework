---
name: kestrel-verify
description: >
  Run Kestrel's Definition of Done on the current branch and report what passed:
  the baseline (./init.sh: repository and AI-DLC checks, lint, typecheck, unit tests
  with coverage floors), then the k3s integration tests and the e2e scenarios when the
  change touches the cluster or the browser flow, the local security scans, the README
  and Tier 3 review checks, and the AI-DLC Gate G3 evidence pack when the branch
  belongs to a spec'd feature. Use before asking for a merge or for Gate G3, or when
  asked "is this ready", "verify", "run the checks".
argument-hint: "[--all | --fast] [--scans]"
---

# Kestrel verify

Run the checks below in order on the current branch, then print one report. This
skill only runs checks and reads files. It never edits code or tests, commits, merges,
pushes, or restarts a server it did not start.

## Arguments

- no argument: run what the change needs (step 2 decides).
- `--all`: run the integration tests and the e2e scenarios whatever the change touches.
- `--fast`: run only step 1 (the baseline).
- `--scans`: also run step 4. It is also run when the change touches `package.json`,
  `pnpm-lock.yaml`, `Dockerfile` or `.github/`.

## 1. Baseline

Run `./init.sh`. It installs from the lockfile, runs `pnpm repo:check` (Tier 3 owners,
coverage floors configured, the AI-DLC config, framework files, specs and knowledge hub),
then lint, typecheck and `pnpm test:coverage` (unit tests and the coverage floors in
`vitest.config.ts`).
If it fails, stop here and report the failing step and its output. Do not continue
with slower checks on a red baseline.

## 2. What the change touches

List the changed files against `main`: `git diff --name-only main...HEAD` plus
`git status --short` for uncommitted work. Then decide:

| Changed paths | Run |
|---|---|
| `src/server/kube/**`, `src/server/http/**`, `src/server/main.ts`, `test/k3s.ts`, `test/**/*.int.test.ts` | `pnpm test:int` |
| `src/web/**`, `src/server/http/**`, `e2e/**`, `playwright.config.ts`, `test/fake-gcp.ts` | `pnpm e2e` |
| only `*.md`, `docs/**`, `aidlc/**`, `.claude/**`, `scripts/**` | neither |

When `src/**` changed and `aidlc/knowledge/` did not, run
`python3 .claude/skills/aidlc-knowledge-hub/scripts/kb_build.py stale` and list the hub pages
whose sources changed (their owners update them; the baseline already fails when a
generated page is out of date).

## 3. Integration and e2e

These need Docker running (k3s runs in a container). Check with `docker info`; if it
is not running, report the step as **not run: Docker is not running** and go on.

1. `pnpm test:int` when step 2 says so.
2. `pnpm e2e` when step 2 says so. Its servers use ports 7450–7454. The user's own
   Kestrel usually listens on 7420 (and a preview on 7421); leave those alone.
3. Afterwards, always run `pnpm exec tsx test/k3s.ts down` to remove the test cluster.

The tests only use the disposable k3s cluster (`test/.k3s/kubeconfig`) and the fake
Google API. If any test would reach a real cluster or real Google Cloud, stop and report it.

## 4. Security scans (with `--scans`)

Run `pnpm repo:check --scans`: gitleaks over the git history and `pnpm audit --prod
--audit-level high`. When `Dockerfile` changed and Docker is running, also build and
scan the image:

```
docker build -t kestrel:verify .
docker run --rm -v /var/run/docker.sock:/var/run/docker.sock aquasec/trivy:0.67.2 image --severity CRITICAL --ignore-unfixed --exit-code 1 kestrel:verify
```

## 5. Review checks (read only)

- **README:** if the change adds or changes a user-visible option, view or safety rule
  (`src/web/**`, the flags in `src/server/main.ts`) and `README.md` is not changed,
  report it as a failure: `.claude/CLAUDE.md` → Mandated requires the README update.
- **Tier 3:** list every changed file that matches a Tier 3 glob in
  `docs/aidlc/risk-tiers.md`. Each needs the person's line-by-line review before it is
  committed. List them in the report; never approve them yourself.
- **Tests not weakened:** in the diff of `*.test.ts`, `e2e/**` and `vitest.config.ts`,
  look for a removed `expect`, an added `.skip`/`.only`, or a lowered coverage
  threshold. Report any you find as a failure.

## 6. AI-DLC Gate G3 evidence (spec'd features only)

When the branch is `feat/NNN-slug` and `aidlc/specs/NNN-slug/` exists, run

```
python3 .claude/skills/aidlc-workflow-status/scripts/aidlc_gate.py G3 --root NNN --base main --tests src e2e test
```

It checks the diff (secrets, debug leftovers, untraced TODOs, missing tests) and that every
acceptance criterion of the done tasks is named by a test. Report its FAIL rows. The pack is
evidence for the person who approves G3 (someone who did not write the change, R6); never
write a row in `gates.md` yourself. For a branch with no feature folder (a light lane),
report this row as **not needed**.

## Failures

When a check fails, report it with the end of its output and the command to run it
again. If the person asks you to fix it, fix the code, not the test. After two failed
repair attempts at the same check, stop and report the failure log.

## Report

End with this table and nothing else after it:

| Check | Result | Detail |
|---|---|---|
| Baseline (`./init.sh`) | PASS / FAIL | tests, coverage, repo checks N/N |
| Integration (`pnpm test:int`) | PASS / FAIL / not needed / not run: reason | |
| E2E (`pnpm e2e`) | PASS / FAIL / not needed / not run: reason | |
| Security scans | PASS / FAIL / not run | |
| README | PASS / FAIL / not needed | |
| Tier 3 files | none / list | need the person's line review |
| Tests not weakened | PASS / FAIL | |
| Knowledge hub | current / pages to update | stale pages and their owners |
| AI-DLC G3 evidence | PASS / FAIL / not needed | failing rows of the gate pack |

Then one line: **Ready for review** when every row is PASS, current, not needed or none, or
**Not ready** with the first thing to fix.
