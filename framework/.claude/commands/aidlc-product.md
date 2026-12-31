---
description: AI-DLC Phase 1, product level. Take a product idea or a big initiative from market research to a PRD, epics with user stories and a roadmap, step by step, before any feature exists
argument-hint: "<the idea, or an initiative> [research|prd|epics|roadmap]"
disable-model-invocation: true
---

Product work for `$ARGUMENTS`, as the Product Owner (`.claude/agents/aidlc-po-agent.md`).

1. Empty: run `python3 .claude/skills/aidlc-workflow-status/scripts/aidlc_status.py`, show its product lines, ask what the idea is, and stop.
2. Check that it needs this level. One capability people already asked for is a feature: say so, point to `/aidlc-new <intent>`, and stop unless
   the person wants to go on. Several features, several kinds of user, or a real doubt about building it at all belong here.
   Several initiatives that must be ready by a planning date: point to `/aidlc-planning`.
3. Take the folder in `aidlc/product/` that matches, or name a new one with a short lower-case name and say which.
4. Pick the step: the one named, or else the first unfinished one. Run one skill per turn, keep its stops, and ask before the next. When the
   person asked for all of it in one go, take each skill's suggested defaults, write every one as an assumption, and present the drafts together:

   | Step | Skill | Writes in `aidlc/product/` | Skip when |
   |---|---|---|---|
   | **research** | `aidlc-market-research` | `<initiative>/market-research.md` (`MF-n`) | an internal tool, or the need is already proven |
   | **prd** | `aidlc-product-requirements` | `<initiative>/prd.md` (`OBJ-n`, `CAP-n`) | the request is one big feature whose purpose is clear |
   | **epics** | `aidlc-epic-breakdown` | `<initiative>/epics.md` (`EP-n`, `EP-n.m`) | never |
   | **roadmap** | `aidlc-roadmap-priorities` | `roadmap.md` | there is no choice about what comes first |

   Research that ends in `learn more` or `no-go` stops here for the person's decision, also in one go, unless they asked for the rest whatever it finds.
5. Every document stays `Status: Draft` until the Product Owner approves it in their own words (R4). None of this is G1.
   When the epics are approved: `/aidlc-new <initiative>/EP-n` starts the first feature.
