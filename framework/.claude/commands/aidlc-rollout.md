---
description: AI-DLC Phase 4 Launch, step 5. Walk the release out ring by ring - preview, main, image - with a smoke check between rings; the owner runs every ring
argument-hint: "<NNN> [preview|main|image]"
disable-model-invocation: true
---

Progressive rollout of `$ARGUMENTS`, as Operations. Kestrel has no traffic to split: the rings in
`operations/deployment-plan.md` are the canary, and a failing smoke check is the automatic stop.

1. **preview** (before G5): ask the owner to restart their preview instance on 7421 from the RC branch
   (`--read-only` first when the release adds a write). Then `/aidlc-smoke 7421 <NNN> preview`. Green: the owner
   tries the changed views. Then G5.
2. **main** (after G5 is approved): the owner asks for the merge; the merge is `git merge --ff-only <branch>` on
   main, run when they ask, then they restart 7420. Then `/aidlc-smoke 7420 <NNN> main`.
3. **image** (optional): the owner pushes a `v*` tag; check the Release workflow and its Trivy scan passed.
4. Between rings, show the signals from the plan and ask before going on. Red at any ring: stop, show the
   plan's rollback, and the owner runs it (`/aidlc-rollback`). Set rollout flags' state in `flags.md` as they widen.

Never restart an instance, merge without being asked, or push a tag yourself (R9).
