# Architecture clarification questions

Offer options with a suggested default.

**Hosting**: AWS / Azure / GCP / on-prem / no preference? Managed services preferred or avoid lock-in?
**Team**: size, languages and frameworks known, DevOps maturity, on-call capacity?
**Existing systems**: what must be integrated or replaced (auth/SSO, ERP, data warehouse)? APIs available?
**Scale**: users and requests now, in 12 months, peak patterns; data volume and growth?
**Data**: sensitive categories, residency, retention, audit needs, analytics/reporting needs?
**Availability and recovery**: acceptable downtime, RPO/RTO, multi-region needed?
**Security and compliance**: SSO, MFA, standards (ISO 27001, SOC 2, PCI, GDPR/PDPA), pen-test expectations?
**Build vs buy**: candidates for SaaS (auth, payments, search, email)? Licensing limits?
**Operations**: who runs it, monitoring stack, release frequency, environments?
**Constraints**: budget ceiling, timeline, mandated stack or vendor?
