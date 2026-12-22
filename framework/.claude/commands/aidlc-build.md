---
description: AI-DLC Phase 3 Develop, step 5. Implement the approved plan until the tests pass, attended or as a worktree agent, in a small batch
argument-hint: "<NNN> <T-nnn> [--unattended]"
disable-model-invocation: true
---

Build `$ARGUMENTS`, as the Developer, with the `aidlc-agent-run` skill.

1. Check: `plan_check.py --require-approved` passes and a red run is recorded (`test_first.py check`). If not, go
   back to `/aidlc-plan` or `/aidlc-tests`.
2. Choose the lane from the plan (`aidlc-agent-run`, "Choose by fit"). `--unattended` is refused when the plan
   touches a Tier 3 file.
   - Attended: on the feature branch, `aidlc-task-implementation` until the ticket's tests pass; nothing outside
     the plan's files.
   - Unattended: dispatch `aidlc-coder-agent` with `isolation: "worktree"`, the ticket and plan paths, the base
     branch, the size cap and `Conversation language: <the language of this conversation>`. Read its whole diff.
3. Record the green run (`test_first.py record-green`), run the baseline check (`[commands] baseline` in `aidlc/config.toml`), commit with `Task: NNN/T-nnn` and the
   model trailer.
4. `batch_check.py --root <NNN> --ticket <T-nnn> --base main` and `plan_check.py ... --require-approved --base main`.
   Over the cap or outside the plan: stop and say so; do not grow the batch. After two failed repairs, stop and
   report. Next: `/aidlc-review <NNN> <T-nnn>`.
