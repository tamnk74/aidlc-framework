---
description: AI-DLC Phase 4 Launch, step 5. Walk the release out ring by ring - preview, main, image - with a smoke check between rings; the owner runs every ring
argument-hint: "<NNN> [preview|main|image]"
disable-model-invocation: true
---

Progressive rollout of `$ARGUMENTS`, as Operations. Where there is no traffic to split, the rings in
`operations/deployment-plan.md` are the canary, and a failing smoke check is the automatic stop.

1. **preview** (before G5): ask the owner to restart their preview instance from the RC branch
   (read-only first when the release adds a write and the project supports it). Then `/aidlc-smoke <preview port> <NNN> preview`. Green: the owner
   tries the changed views. Then G5.
2. **main** (after G5 is approved): the owner asks for the merge; the merge is `git merge --ff-only <branch>` on
   main, run when they ask (the guard asks them to confirm), then they restart their instance. Then `/aidlc-smoke <port> <NNN> main`.
3. **image** (optional): the owner pushes a version tag; check the release workflow and its image scan passed.
4. Between rings, show the signals from the plan and ask before going on. Red at any ring: stop, show the
   plan's rollback, and the owner runs it (`/aidlc-rollback`). Set rollout flags' state in `flags.md` as they widen.

Never restart an instance, merge without being asked, or push a tag yourself (R9).
