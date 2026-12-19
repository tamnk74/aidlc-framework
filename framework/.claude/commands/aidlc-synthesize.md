---
description: AI-DLC Phase 1, Research Synthesis. Themes weighed by independent sources, contradictions with who decides, a comparison of approaches against our requirements, insights and evidence gaps
argument-hint: "<NNN> [the question, e.g. compare these three authentication approaches]"
disable-model-invocation: true
---

Research synthesis for `$ARGUMENTS`, as the Product Owner / Analyst (`.claude/agents/aidlc-po-agent.md`).

1. Check that `inception/sources.md` and `extracted.md` exist. If not, stop and point to `/aidlc-extract`.
2. Run the `aidlc-research-synthesis` skill. Outside material (technical docs, competitors, market) is
   registered and cited like any source; only public material goes to a web search. A comparison takes
   its criteria from our own requirements and ends with a recommendation marked as a proposal for Ideate.
   Do not resolve a contradiction yourself: name who decides.
3. Run `source_check.py` and fix what it reports.
4. Show the themes, the comparison, the contradictions with their owners and the evidence gaps.
   Next: `/aidlc-analyze <NNN> requirements`.
