# Question bank for Inception clarification

Pick only what the intent leaves open. Rewrite each question in the user's domain language and attach options.

## Contents
1. Users and goals
2. Scope and boundaries
3. Functional behavior
4. Data and integrations
5. Non-functional requirements
6. Constraints, risks, and success

## 1. Users and goals
- Who are the primary users, and is there an admin/operator role? Are there external parties (customers, partners, regulators)?
- What problem hurts most today, and how do they cope without this?
- What does success look like in 3-6 months? Which metric moves?
- Who approves or pays, and does that person differ from the user?

## 2. Scope and boundaries
- Greenfield, or does this extend/replace an existing system? What must it coexist with?
- What is the smallest version that would be worth shipping (MVP)?
- What is explicitly out of scope for now?
- Which platforms: web, mobile, API only, internal tool?

## 3. Functional behavior
- Walk through the main happy path: what does the user do first, and what happens next?
- What are the important failure/exception cases (payment fails, data missing, duplicate entry)?
- Which actions need approval, audit trail, notifications, or undo?
- Are there roles/permissions or multi-tenancy?
- When something this reads is refused, down or answers only in part, what should the user see? (Never an empty or
  healthy result: ask what "not checked" looks like, and what a script's exit code says.)

## 4. Data and integrations
- What data is created, stored, or imported? Any sensitive categories (PII, payment, health)?
- Can what it shows, saves or sends carry a credential someone typed into a file, log line or command?
- Which external systems must it integrate with (auth/SSO, payments, email, ERP)? Do they have APIs?
- Data volume now and in a year? Any migration from existing data?

## 5. Non-functional requirements
Ask for measurable targets; offer ranges as options.
- Performance: expected concurrent users, response time expectations.
- Availability: acceptable downtime (e.g. business hours only vs 99.9%).
- Security & privacy: authentication method, encryption, data residency, retention.
- Compliance: GDPR, PDPA, HIPAA, PCI-DSS, SOC 2, industry rules.
- Scalability, accessibility (WCAG level), localization/languages, browser/device support.
- Observability, backup/recovery, cost ceiling.

## 6. Constraints, risks, and success
- Deadline or fixed milestone? Team size and skills? Mandated tech stack or cloud?
- Biggest risk or unknown the stakeholders worry about?
- Who must validate the requirements before work starts?

## Question style examples

Weak: "What are the performance requirements?"

Better:
> 7. How many people will use it at the same time at peak?
>    a) Under 50 (internal team) (suggested)  b) 50-1,000  c) 1,000+  d) Not sure / Other

Weak: "Do you need security?"

Better:
> 9. How should users sign in?
>    a) Company SSO  b) Email + password  c) Social login  d) No login needed  e) Other