---
name: aidlc-release-candidate
description: Developer and Operations skill, AI-DLC Phase 4 (Launch), first step. Collect the merged work in a release candidate, meaning every commit since the last release with the tickets it implements and each ticket's risk tier, flag, rollback plan, G3 approval and review record, draft the release notes from the tickets, track rollout flags with an owner and a removal date, and check the Launch entry criteria with a script. Use whenever the user says what is in this release, release candidate, collect the merged PRs, release notes, changelog, are we ready to start launch, which flags are still on, or stale flags, even if they only say "what are we shipping?".
---

# AI-DLC release candidate

Launch takes in work that review already approved. Before running anything, list exactly what that work is: which commits, which tickets, at which tier, behind which flag, undone how. A release whose contents nobody can list cannot be validated or rolled back with confidence.

**Default reading.** The release candidate (RC) is a git ref, normally the feature branch with every ticket merged into it. The base is the last `v*` tag, or the default branch when there is none. The release itself is the merge or deploy the approver asks for (G5), then optionally a `v*` tag; the project's deployment plan says how it ships. Release evidence lives in `<feature>/operations/release/`.

## Workflow

1. **Build the manifest**:
   ```bash
   python3 .claude/skills/aidlc-release-candidate/scripts/release_manifest.py build --root NNN [--base v1.2.0] [--version v1.3.0]
   ```
   It writes `operations/release/manifest.md` (commits, tickets with tier, flag, rollback, G3 and review, and draft release notes) and, the first time, `operations/release/flags.md` for the rollout flags.
2. **Check the entry criteria**:
   ```bash
   python3 .claude/skills/aidlc-release-candidate/scripts/release_manifest.py check --root NNN
   ```
   Every code commit names its ticket or defect; every ticket has its tier, flag and rollback, an approved G3 row and a signed review record. A FAIL is sent back to Develop with the ticket named. It is not fixed here.
3. **Edit the release notes** with the owner: plain English, what the user can now do, one line each. Name any change to a safety rule or a flag in the README's words (Mandated: the README changes with it).
4. **Flags.** Each rollout flag has an owner and a removal date from its ticket. As the rollout widens, a person sets its state in `flags.md` (off, partial, full). When a flag is fully on, add a removal task to `construction/tasks.md`: a ticket of its own. A flag past its removal date is debt; raise it in Curate.

## Rules

- The manifest describes what was merged; it never adds work. A commit that does not belong goes back out, or into its own release.
- Permanent product flags and safety switches (read-only mode, deletion opt-ins) are not rollout flags and are never removed by this process.
- The release notes are a draft until the owner edits them; the AI does not publish them.
