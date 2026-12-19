---
description: AI-DLC Phase 4 Launch. Create or optimize a CI/CD workflow, the Dockerfile or compose.yaml - least privilege, no AI deploy path - and stop for a person to read it before it takes effect
argument-hint: "<ci|release|codeql|docker|compose> <what to change>"
disable-model-invocation: true
---

Pipeline change: $ARGUMENTS. With the `aidlc-pipeline-change` skill. These files are Tier 3.

1. Read the current definition and `pipeline_check.py` on it. Say what is slow, broad or risky now.
2. Make the smallest change that does the job, in the repo's style (pinned versions, `permissions: contents: read`
   at the top, writes only on the job that needs them, `timeout-minutes`, deploy or publish only on a `v*` tag).
3. Run `pipeline_check.py`, and the project's check command (actionlint). For a Dockerfile, build it locally when Docker is
   available (`docker build -t aidlc-check .`); never push it.
4. Show the full diff and ask the person to read it. Record `operations/release/pipeline-review.md` (files, what
   changes, permissions held, `Read by: <name> on <date>` only on hearing it, R4). It takes effect only after
   that, through G3 like any code. The AI never pushes a tag or publishes an image (R9).
