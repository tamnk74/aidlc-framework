---
description: AI-DLC Phase 1 Analyze for a feature, step by step. Gather and extract, synthesize, draft, risks, gaps and questions, human review and stakeholder validation, stories, Requirements Brief, ready for G1
argument-hint: "<NNN> [extract|synthesize|requirements|risks|gaps|validate|stories|brief] [what to revise]"
disable-model-invocation: true
---

Phase 1 Analyze for `$ARGUMENTS`, as the Product Owner / Analyst (`.claude/agents/aidlc-po-agent.md`).

1. Check the status of the feature. If G2 (Spec Freeze) is already approved, stop: changes now go
   through `/aidlc-cr` (R3).
2. Pick the step: the one named in the arguments, or else the first unfinished one. Run one skill per
   turn, keep its stops (questions wait for answers, drafts wait for the person), ask before the next:

   | Workflow step | Step | Skill | Writes in `inception/` |
   |---|---|---|---|
   | 1 Gather raw input (classify first) | **extract** | `aidlc-requirements-extraction` | `sources.md`, `extracted.md` |
   | 2 AI processing | **synthesize** (two or more sources, or outside research) | `aidlc-research-synthesis` | `research-synthesis.md` |
   | 2 AI processing | **requirements** | `aidlc-requirements-analysis` stages 2-3 (questions, then the draft) | `questions.md`, `requirements.md` |
   | 2 AI processing | **risks** | `aidlc-risk-identification` | risk register in `requirements.md` |
   | 2 AI processing | **gaps** | `aidlc-gap-analysis`, then `aidlc-question-sweep` for the questions missed | `gap-analysis.md`, `OQ-n`, `A-n` |
   | 3-4 Human review, stakeholder validation | **validate** | `aidlc-stakeholder-validation` | `validation.md` (`DEC-n`) |
   | 5 Write the Requirements Brief | **stories**, then **brief** | `aidlc-requirements-analysis` stage 4, then `aidlc-requirements-brief` | `user-stories.md`, `units-of-work.md`, `requirements-brief.md` |
3. Lanes: a **small change** runs requirements, the "always" lenses of gaps, the safety and
   dependency categories of risks, validate (human review only), stories and a short brief.
4. When `brief_check.py` passes and the traceability check in `units-of-work.md` is clean, say: G1 is
   ready, type `/aidlc-gate G1 <NNN>`. After G1, Ideate starts from the brief: `/aidlc-ideate <NNN>`.
