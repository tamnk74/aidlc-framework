#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-ops-feedback-loop/scripts/feedback_triage.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
const { argparse, csv } = $.std;
/*Rank and route production feedback for the next AI-DLC cycle.

Usage: feedback_triage.mjs feedback.csv [--out triage.md] [--top 5]
CSV columns: id,source,summary,type,reach,impact,confidence,effort (type: bug|enhancement|nfr|debt|question)
Score = reach * impact * confidence / effort. */

export const ROUTE = $.dict({
  bug: "Defect log + regression test case (aidlc-test-execution / aidlc-test-case-design)",
  enhancement: "New story via requirements analysis (aidlc-requirements-analysis)",
  nfr: "Requirements/NFR change + SLO update, ADR if architectural (aidlc-observability-slo / aidlc-adr-records)",
  debt: "Task row in the breakdown (aidlc-task-breakdown)",
  question: "Clarification / documentation (aidlc-requirements-analysis)",
});
export function num(v, d) {
  try {
    return $.float(v);
  } catch ($$e) {
    if ($.is_error($$e, $.TypeError, $.ValueError)) {
      return d;
    } else {
      throw $$e;
    }
  }
}

export function main() {
  let it, t, reach, impact, conf, eff, i, n;
  const ap = argparse.ArgumentParser();
  ap.add_argument("csv");
  ap.add_argument("--out");
  ap.add_argument("--top", { type: $.int, default: 5 });
  const a = ap.parse_args();
  const [items, warns] = [[], []];
  for (const r of $.iter(csv.DictReader($.open(a.csv, { encoding: "utf-8" })))) {
    t = $.lower($.strip($.or($.get(r, "type"), () => "")));
    if (!$.in_(t, ROUTE)) {
      $.append(warns, `${$.str($.get(r, "id"))}: unknown type '${$.str(t)}', defaulting to question`);
      t = "question";
    }
    [reach, impact] = [num($.get(r, "reach"), 1), num($.get(r, "impact"), 1)];
    [conf, eff] = [num($.get(r, "confidence"), 0.5), $.max(num($.get(r, "effort"), 3), 0.5)];
    if (!$.T($.get(r, "reach")) || !$.T($.get(r, "impact"))) {
      $.append(warns, `${$.str($.get(r, "id"))}: reach/impact missing, defaults used (score is weak)`);
    }
    $.append(items, $.dict([...$.items(r), ["type", t], ["score", $.over($.times($.times(reach, impact), conf), eff)]]));
  }
  $.sort(items, { key: (x) => $.neg($.at(x, "score")) });
  let out = ["# Feedback triage", "", "| Rank | ID | Type | Summary | Score | Source | Route |", "|---|---|---|---|---|---|---|"];
  for ([i, it] of $.iter($.enumerate(items, 1))) {
    $.append(out, `| ${$.str(i)} | ${$.str($.get(it, "id"))} | ${$.str($.at(it, "type"))} | ${$.str($.get(it, "summary", ""))} | ${$.fmt($.at(it, "score"), ".1f")} | ${$.str($.get(it, "source", ""))} | ${$.str($.at($.split($.at(ROUTE, $.at(it, "type")), " ("), 0))} |`);
  }
  out = $.iadd(out, ["", "## Story skeletons for top enhancements", ""]);
  const enh = $.slice(items.filter((i) => $.at(i, "type") === "enhancement"), null, a.top);
  for (const it of $.iter(enh)) {
    out = $.iadd(out, [
      `### ${$.str($.get(it, "id"))}: ${$.str($.get(it, "summary", ""))}`,
      "**As a** <persona>, **I want** <capability> **so that** <outcome>.",
      `Traces to feedback: ${$.str($.get(it, "id"))} | Priority: <Must/Should/Could> | Acceptance criteria: to be drafted in requirements analysis`, "",
    ]);
  }
  if (!$.T(enh)) {
    $.append(out, "None.\n");
  }
  out = $.iadd(out, ["## Routing summary", ""]);
  for (t of $.iter(ROUTE)) {
    n = $.sum(items.filter((i) => $.eq($.at(i, "type"), t)).map((i) => 1));
    if ($.T(n)) {
      $.append(out, `- ${$.str(t)}: ${$.str(n)} item(s) -> ${$.str($.at(ROUTE, t))}`);
    }
  }
  if (warns.length > 0) {
    out = $.iadd(out, $.plus(["", "## Data quality warnings", ""], warns.map((w) => `- ${$.str(w)}`)));
  }
  out = $.iadd(out, ["", "Ranking is advisory. Security, data-loss and legal items override the score. The product owner decides scope."]);
  const text = ($.join("\n", out) + "\n");
  $.print(text);
  if ($.T(a.out)) {
    $.open(a.out, "w", { encoding: "utf-8" }).write(text);
  }
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
