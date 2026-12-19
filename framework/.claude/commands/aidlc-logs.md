---
description: AI-DLC Phase 5 Curate. Read Kestrel's own logs against the baseline - error rate, latency and new error codes per route - without copying cluster names or messages. Read-only
argument-hint: "<log file> [--since 24h] [--route /api/...] [--save-baseline]"
disable-model-invocation: true
---

Analyze the logs at `$ARGUMENTS` with the `aidlc-log-analysis` skill.

1. Ask the owner where their instance's stderr goes (`pnpm start --no-open 2>> ~/kestrel.log`, or
   `docker compose logs kestrel`). Never ask for logs to be pasted; read the file.
2. `python3 .claude/skills/aidlc-log-analysis/scripts/log_scan.py <file> [--since 24h]`. With no baseline
   yet, the first quiet day becomes it: `--save-baseline`, after the owner agrees the period was normal.
3. Explain each anomaly: what it is, which route or state file, how it differs from the baseline.
4. Route each one: an unhandled error or a 5xx jump → `/aidlc-triage`; a slow route → `/aidlc-perf`;
   a new error code users hit → a runbook entry (`aidlc-incident-response`) or a backlog item.
