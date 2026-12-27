#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-observability-slo/scripts/slo_calc.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
const { argparse } = $.std;
/*Error budget and multi-window burn-rate alert thresholds for an availability-style SLO.

Usage: slo_calc.mjs --slo 99.9 [--window-days 30] [--rps 50] [--metric http_requests_total] [--prometheus] */

// (burn rate, long window, short window, severity)  per the multi-window multi-burn-rate approach
export const ALERTS = [$.tuple([14.4, "1h", "5m", "page"]), $.tuple([6, "6h", "30m", "page"]), $.tuple([3, "1d", "2h", "ticket"]), $.tuple([1, "3d", "6h", "ticket"])];
export const HOURS = $.dict({ "1h": 1, "6h": 6, "1d": 24, "3d": 72 });
export function main() {
  let total, used, m, thr, e, $$1;
  const ap = argparse.ArgumentParser();
  ap.add_argument("--slo", { type: $.float, required: true, help: "target percent, e.g. 99.9" });
  ap.add_argument("--window-days", { type: $.float, default: 30 });
  ap.add_argument("--rps", { type: $.float, help: "average requests per second, to express budget in requests" });
  ap.add_argument("--metric", { default: "http_requests_total" });
  ap.add_argument("--prometheus", { action: "store_true" });
  const a = ap.parse_args();
  if (!(($.lt(0, ($$1 = a.slo)) && $.lt($$1, 100)))) {
    throw $.error(new $.SystemExit("--slo must be between 0 and 100 (exclusive)"));
  }
  const budget = $.minus(1, $.over(a.slo, 100));
  const minutes = $.times($.times(a.window_days, 24), 60);
  $.print(`# Error budget for SLO ${$.fmt(a.slo, "g")}% over ${$.fmt(a.window_days, "g")} days\n`);
  $.print(`Allowed failure ratio: ${$.fmt(budget, ".5%")}`);
  $.print(`Allowed full downtime: ${$.fmt($.times(minutes, budget), ".1f")} minutes (${$.fmt($.over($.times(minutes, budget), 60), ".2f")} hours) per window`);
  if ($.T(a.rps)) {
    total = $.times($.times(a.rps, minutes), 60);
    $.print(`At ${$.fmt(a.rps, "g")} req/s: about ${$.fmt(total, ",.0f")} requests per window, ${$.fmt($.times(total, budget), ",.0f")} may fail`);
  }
  $.print("\n## Burn-rate alerts (alert when BOTH windows exceed the rate)\n");
  $.print("| Burn rate | Long window | Short window | Error ratio threshold | Budget used in long window | Severity |");
  $.print("|---|---|---|---|---|---|");
  for (const [br, lw, sw, sev] of $.iter(ALERTS)) {
    used = $.over($.times(br, $.at(HOURS, lw)), $.times(a.window_days, 24));
    $.print(`| ${$.fmt(br, "g")}x | ${$.str(lw)} | ${$.str(sw)} | > ${$.fmt($.times(br, budget), ".5%")} | ${$.fmt(used, ".1%")} | ${$.str(sev)} |`);
  }
  if ($.T(a.prometheus)) {
    m = a.metric;
    $.print("\n## Prometheus-style rules (adapt metric and label names; untested until applied)\n```yaml");
    $.print("groups:\n  - name: slo-burn\n    rules:");
    for (const [br, lw, sw, sev] of $.iter(ALERTS)) {
      thr = $.times(br, budget);
      e = (w) => `(sum(rate(${$.str(m)}{code=~"5.."}[${$.str(w)}])) / sum(rate(${$.str(m)}[${$.str(w)}])))`;
      $.print(`      - alert: SLOBurn${$.replace($.replace($.str(br), ".0", ""), ".", "_")}x_${$.str(lw)}\n        expr: ${$.str(e(lw))} > ${$.fmt(thr, ".6f")} and ${$.str(e(sw))} > ${$.fmt(thr, ".6f")}`);
      $.print(`        labels: {severity: ${$.str(sev)}}\n        annotations:\n          summary: "Burning error budget at ${$.fmt(br, "g")}x"\n          runbook: "<link to runbook>"`);
    }
    $.print("```");
  }
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
