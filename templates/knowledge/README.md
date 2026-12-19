---
title: Knowledge hub
audience: [po, designer, architect, developer, qa, ops]
summary: Where each role starts to learn how this system works, and how the hub is kept true.
owner: architect
reviewed: {{date}}
sources:
  - .claude/CLAUDE.md
---

# Knowledge hub

The system context for people and AI. Start with your role's guide, then follow its links.

| Role | Guide |
|---|---|
| Product Owner | [roles/product-owner.md](roles/product-owner.md) |
| Designer | [roles/designer.md](roles/designer.md) |
| Architect | [roles/architect.md](roles/architect.md) |
| Developer | [roles/developer.md](roles/developer.md) |
| QA | [roles/qa.md](roles/qa.md) |
| Operations | [roles/operations.md](roles/operations.md) |

Add curated pages under `product/`, `design/` and `engineering/` with front matter (title, audience, summary,
owner, reviewed, sources). Build the index and check the hub with
`python3 .claude/skills/aidlc-knowledge-hub/scripts/kb_build.py build` and `... check`.
