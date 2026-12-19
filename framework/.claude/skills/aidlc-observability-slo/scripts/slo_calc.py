#!/usr/bin/env python3
"""Error budget and multi-window burn-rate alert thresholds for an availability-style SLO.

Usage: slo_calc.py --slo 99.9 [--window-days 30] [--rps 50] [--metric http_requests_total] [--prometheus]
"""
import argparse

# (burn rate, long window, short window, severity)  per the multi-window multi-burn-rate approach
ALERTS = [(14.4, "1h", "5m", "page"), (6, "6h", "30m", "page"), (3, "1d", "2h", "ticket"), (1, "3d", "6h", "ticket")]
HOURS = {"1h": 1, "6h": 6, "1d": 24, "3d": 72}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--slo", type=float, required=True, help="target percent, e.g. 99.9")
    ap.add_argument("--window-days", type=float, default=30)
    ap.add_argument("--rps", type=float, help="average requests per second, to express budget in requests")
    ap.add_argument("--metric", default="http_requests_total")
    ap.add_argument("--prometheus", action="store_true")
    a = ap.parse_args()
    if not 0 < a.slo < 100:
        raise SystemExit("--slo must be between 0 and 100 (exclusive)")
    budget = 1 - a.slo / 100
    minutes = a.window_days * 24 * 60
    print(f"# Error budget for SLO {a.slo:g}% over {a.window_days:g} days\n")
    print(f"Allowed failure ratio: {budget:.5%}")
    print(f"Allowed full downtime: {minutes * budget:.1f} minutes ({minutes * budget / 60:.2f} hours) per window")
    if a.rps:
        total = a.rps * minutes * 60
        print(f"At {a.rps:g} req/s: about {total:,.0f} requests per window, {total * budget:,.0f} may fail")
    print("\n## Burn-rate alerts (alert when BOTH windows exceed the rate)\n")
    print("| Burn rate | Long window | Short window | Error ratio threshold | Budget used in long window | Severity |")
    print("|---|---|---|---|---|---|")
    for br, lw, sw, sev in ALERTS:
        used = br * HOURS[lw] / (a.window_days * 24)
        print(f"| {br:g}x | {lw} | {sw} | > {br * budget:.5%} | {used:.1%} | {sev} |")
    if a.prometheus:
        m = a.metric
        print("\n## Prometheus-style rules (adapt metric and label names; untested until applied)\n```yaml")
        print("groups:\n  - name: slo-burn\n    rules:")
        for br, lw, sw, sev in ALERTS:
            thr = br * budget
            e = lambda w: f'(sum(rate({m}{{code=~"5.."}}[{w}])) / sum(rate({m}[{w}])))'
            print(f"      - alert: SLOBurn{str(br).replace('.0', '').replace('.', '_')}x_{lw}\n        expr: {e(lw)} > {thr:.6f} and {e(sw)} > {thr:.6f}")
            print(f"        labels: {{severity: {sev}}}\n        annotations:\n          summary: \"Burning error budget at {br:g}x\"\n          runbook: \"<link to runbook>\"")
        print("```")


if __name__ == "__main__":
    main()
