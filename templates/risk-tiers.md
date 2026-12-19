# Risk Tiers by Path: {{name}}

<!--
Read by the AI-DLC checkers (aidlc_develop.py, tier_check.py). Keep the table format `| \`glob\` | tier | why |`.
Globs use shell `case` matching (`*` also crosses `/`). A file matching several rows takes the HIGHEST tier;
a file matching none is Tier 2.

Tier 1: low risk, an agent may work alone and a quick review is enough (docs, tests, guidance).
Tier 2: ordinary product code, reviewed by a person who did not write it.
Tier 3: a human writes or line-reviews the change, and the mutation gate applies. Put here what must never
break: authentication, authorization, money, personal data, secrets, migrations, deployment, CI.
Add your own rows: `/aidlc-adopt` asks you for them.
-->

| Path glob | Tier | Why |
|-----------|------|-----|
{{rows}}
