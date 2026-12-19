# Incident process

**Severity**
- Sev1: full outage or data loss/security breach; page immediately; update stakeholders every 30 min.
- Sev2: major function degraded for many users; page; update every 60 min.
- Sev3: partial or minor impact with workaround; ticket, handle in business hours.

**Roles**: Incident commander (decides, keeps focus), Operations lead (hands on diagnosis and fixes), Communications lead (status updates), Scribe (timeline). One person can hold several roles in small teams, but name them.

**Flow**: detect -> declare severity -> assign roles -> mitigate (restore service first) -> communicate -> verify -> resolve -> postmortem within 5 business days for Sev1/Sev2.

**Status update template**
"[Sev2] Bookings API errors. Impact: ~20% of booking attempts failing since 14:05 UTC. Status: mitigating (rollback in progress). Next update: 15:00 UTC. Owner: <name>."

**Postmortem rules**: blameless, facts first, every action has an owner and a date, actions become tasks.
