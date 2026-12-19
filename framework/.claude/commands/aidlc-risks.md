---
description: AI-DLC Phase 1, Risk Identification. Risks, dependencies and blockers from the requirements, the tech stack, the project's rules and Curate's evidence, ranked, each with a mitigation and an owner
argument-hint: "<NNN> [top N]"
disable-model-invocation: true
---

Risk identification for `$ARGUMENTS`, as the Product Owner / Analyst (`.claude/agents/aidlc-po-agent.md`),
with the Architect for technical risks.

1. Check that `inception/requirements.md` exists (a draft is enough). If not, stop and point to
   `/aidlc-analyze <NNN> requirements`.
2. Run the `aidlc-risk-identification` skill: read the stack and the code the intent touches, walk the
   risk categories, add Curate's evidence, write the register (`RK-nn`) in `requirements.md`.
3. Run `risk_check.py` (add `--top N` when asked) and fix what it reports.
4. Lead with the top risks, each with its mitigation and owner, then the blockers and who can unblock
   them. Stop for the person to confirm owners or accept risks by name.
