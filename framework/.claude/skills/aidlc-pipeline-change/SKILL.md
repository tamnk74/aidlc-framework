---
name: aidlc-pipeline-change
description: Developer and Operations skill, AI-DLC Phase 4 (Launch). Create or optimize the CI/CD pipeline (GitHub Actions workflows) and the container definitions (Dockerfile, compose.yaml) from the repo's conventions, keep them least-privilege with no path for an AI to deploy, check them with a script, and have a person read every change before it takes effect. Use whenever the user asks to add or change a GitHub Actions workflow, speed up CI, add a pipeline step, write or optimize a Dockerfile, multi-stage build, compose file, deployment script, release workflow, pin actions, or harden the pipeline, even if they only say "make CI faster".
---

# AI-DLC pipeline and container changes

The pipeline decides what reaches users and with which credentials, so a change to it is treated like a change to the highest-risk code: small, least-privilege, and read by a person before it takes effect. Agents draft pipeline and infrastructure code; they never hold publish or deploy credentials and never run a deploy.

**This project's pipeline** is whatever it keeps under `.github/workflows/` (typically CI on every push and PR: lint, typecheck, tests, coverage, the AI-DLC checks; a scan workflow; a release workflow that runs only on a `v*` tag a person pushes), plus its `Dockerfile` and compose file if it has them. Read them, and the `[pipeline]` table of `aidlc/config.toml` (credential directories, bind address), before changing anything.

## Workflow

1. **Read the current definitions** and the rules that bind them: `.claude/CLAUDE.md` (bind address, read-only mounts, no new Google writes), `docs/aidlc/risk-tiers.md` (the Dockerfile, workflows and compose file are Tier 3), and R9 (AI prepares, people deploy).
2. **Change the smallest thing** that does the job, following the existing style:
   - CI speed: cache (`actions/setup-node` with `cache: <package manager>`), `concurrency` with cancel-in-progress, split slow jobs (integration and e2e) so the fast ones report first, `timeout-minutes` on every job.
   - Least privilege: top-level `permissions: contents: read`; a write only on the one job that needs it, with a comment why; pin third-party actions to a commit SHA; never `pull_request_target`; no secret in a job that runs on pull requests.
   - Deploy and publish steps run only on a `v*` tag or a manual run, never on push or PR.
   - Container: versioned base images, multi-stage, non-root `USER`, a `HEALTHCHECK`, no secret in ENV/ARG, the user's credentials mounted read-only and never copied in.
3. **Check**:
   ```bash
   python3 .claude/skills/aidlc-pipeline-change/scripts/pipeline_check.py
   ```
   The project's repo-check command (see `[commands]` in `aidlc/config.toml`) may also run actionlint on the workflows.
4. **A person reads it before it takes effect.** Show the diff of every changed definition. Record in `operations/release/pipeline-review.md` the files, what they do differently, the permissions they hold, and `Read by: <name> on <date>` only when the person says so (R4). Then `pipeline_check.py --root NNN --base main` checks the record covers every changed definition.

## Rules

- The AI never pushes a tag, publishes an image or runs `docker push`, an orchestrator apply, a cloud CLI deploy or `terraform apply` (R9).
- A workflow change ships through the same G3 review as code, at Tier 3.
- A warning is not ignored silently: fix it or say in the review why it stays (for example, a job-level `packages: write` on the tag-only release job).
