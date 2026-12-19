---
title: Spike and security fix
description: Answering a question the spec cannot, and fixing a vulnerability quietly.
---

## Spike

**When:** a question the spec cannot answer yet ("can the orders service stream updates without hitting the database's connection limit?").

- A time-boxed task. The output is an answered question or an ADR, never production code.
- Throwaway code stays out of the source tree. If the answer is "yes, build it", it becomes a decision in the next
  feature's design note.

## Security fix

**When:** a vulnerability report, or a security incident such as a leaked credential or a change that wrote data it should not have.

- The bug-fix lane, plus a threat row (`TM-nnn`) and a security test case that proves the hole stays closed.
- Details stay out of public text (commit messages, issues) until it is fixed.
- A change to a Tier 3 path (`docs/aidlc/risk-tiers.md`) is reviewed line by line at G3.
- An incident gets a post-incident review in Curate (`/aidlc-pir`), with its AI section when an agent wrote or
  reviewed the change, and at least one rule, skill, instruction or eval action. See [When something breaks](/aidlc-framework/operate/incidents/).
