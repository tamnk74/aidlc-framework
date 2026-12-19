# Kestrel's reading of the Release Plan

Kestrel has no hosted environment, so "deploy" and "progressive delivery" mean something concrete and small.
Fill `operations/deployment-plan.md` (the sections the gate checks) with these answers, and add the
sections below. `predeploy_check.py` checks the standard headings; `aidlc_gate.py G5` checks the rest.

## What ships

The manifest's tickets (`operations/release/manifest.md`) and the edited release notes. Name the flag
each one ships behind, or `none` with its reason.

## Rings

Widen one ring at a time; each ring has a signal that must be green before the next.

| Ring | Who runs what | Signal to widen | Signal to roll back |
|---|---|---|---|
| 0 Release candidate | the suites on the RC (`assurance_run.py`) | assurance green, no new mutation survivor | any red step |
| 1 Preview | the owner restarts the preview instance on 7421 from the RC branch (`pnpm start --no-open --port 7421`, `--read-only` first when the release adds a write) | `smoke.py --ring preview` passes; the owner uses the changed views | a smoke failure, a wrong value, an error in the console log |
| 2 Main | after G5, the owner fast-forwards `main` and restarts the 7420 instance | `smoke.py --ring main` passes | same as ring 1 |
| 3 Image (optional) | the owner pushes a `v*` tag; `release.yml` builds, scans and publishes the image | the Trivy scan passes; the image starts with `compose.yaml` | a critical CVE; the container does not start |

The AI never restarts the owner's instances, never merges and never pushes a tag (R9). It runs the smoke
checks against an instance the owner started, and says what to run next.

## Signals and automatic rollback

There is no traffic to split, so the automatic trigger is the smoke check: a failing `smoke.py` run stops
the widening, and the plan names the rollback to run. The owner pulls the trigger; name them.

## Rollback

One of:
- **Flag off**: restart without the rollout flag (e.g. drop `--new-fleet-view`), when the ticket has one.
- **Tested revert**: `git revert --no-edit <base>..<rc>` on main (or `git revert <sha>` for one commit),
  then restart. Rehearse it before G5 with `rollback_rehearse.py`; the gate fails without a green
  rehearsal for the current RC.
- **Previous image**, for ring 3: set `image:` in `compose.yaml` to `ghcr.io/<owner>/kestrel:<previous tag>`
  and run `docker compose up -d --no-build` (the owner runs it).

State files: say what an older Kestrel does with data the new one wrote (it should ignore unknown
fields; see `operations/release/migrations.md`).

## Who decides

The release approver in `[people]` approves G5 and asks for the merge; the owner runs every ring.
