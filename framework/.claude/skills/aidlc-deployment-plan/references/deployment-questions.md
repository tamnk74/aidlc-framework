# Deployment clarification questions

**Hosting and tooling**: cloud and services, CI/CD tool, container or serverless, IaC tool?
**Environments**: dev / test / staging / production? Is staging production-like? Data refresh?
**Cadence**: release frequency; fixed windows or continuous?
**Strategy**: rolling, blue-green, canary, feature flags? Tolerance for brief downtime?
**Data**: schema migrations, volume, backward compatibility needs, backup before release?
**Approvals**: who approves production deploys? Change-advisory process? Compliance evidence?
**Operations**: on-call coverage during release, rollback authority, communication channels, customer notice?
**Constraints**: freeze periods, regional rollout, regulatory notification?
