#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-workflow-status/scripts/aidlc_metrics.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "./aidlc_rt.mjs";
import * as S from "./aidlc_specs.mjs";
import * as aidlc_config from "./aidlc_config.mjs";
import * as aidlc_run from "./aidlc_run.mjs";
import * as aidlc_trace from "./aidlc_trace.mjs";
const { argparse, datetime, json, os, sys } = $.std;
const __doc__ = `Lifecycle metrics measured from the spec folders (framework section 8).

Usage:
  aidlc_metrics.mjs                       # one column per feature
  aidlc_metrics.mjs --root 001            # one feature
  aidlc_metrics.mjs --format json

Everything here is counted from files a gate approved or a script wrote: requirements, the gate
log, change requests, test cases, results, defects, tasks. Nothing is estimated. An empty cell
means the artifact does not exist yet. Delivery metrics (deployment frequency, lead time for
changes, change failure rate, time to restore) come from the project's own DORA tooling.
`;

export function day(s) {
  try {
    return datetime.date.fromisoformat($.slice($.strip($.or(s, () => "")), null, 10));
  } catch ($$e) {
    if ($.is_error($$e, $.ValueError)) {
      return null;
    } else {
      throw $$e;
    }
  }
}

export function pct(done, total) {
  return ($.T(total) ? $.round($.over($.times(100, done), total)) : null);
}

export function measure(F, gate_log = "gates.md") {
  let r;
  const [st, req] = [S.stories(F), S.requirements(F)];
  const acs = $.sum($.arr($.values(st)).map((d) => $.len($.at(d, "acs"))));
  const rows = S.gate_rows(F, gate_log);  // history: what was written, in strict mode too
  const first = $.dict();
  for (r of $.iter(rows)) {
    if ($.startswith($.at(r, "decision"), "approved") && !$.in_($.at(r, "gate"), first) && $.T(day($.get(r, "date")))) {
      $.put(first, $.at(r, "gate"), day($.get(r, "date")));
    }
  }
  const span = (a, b) => ($.in_(a, first) && $.in_(b, first) ? $.minus($.at(first, b), $.at(first, a)).days : null);
  const crs = S.change_requests(F);
  const tr = aidlc_trace.build(F);
  const done = $.sum($.arr($.at(tr, "links")).map((l) => $.at(l, "done")));
  const total = $.sum($.arr($.at(tr, "links")).map((l) => $.at(l, "total")));
  const [tcs, res, defs, tasks] = [S.test_cases(F), S.results(F), S.defects(F), S.tasks(F)];
  const latest = $.arr(tcs).filter((t) => $.in_($.at(t, "id"), res)).map((t) => $.upper($.at($.at(res, $.at(t, "id")), "result")));
  const judged = latest.filter((r) => $.in_(r, $.tuple(["PASS", "FAIL", "BLOCKED"])));
  const must = $.arr(tcs).filter((t) => $.in_($.at(t, "id"), res) && $.at(t, "priority") === "Must").map((t) => $.upper($.at($.at(res, $.at(t, "id")), "result")));
  const must_j = must.filter((r) => $.in_(r, $.tuple(["PASS", "FAIL", "BLOCKED"])));
  const open_d = $.arr(defs).filter((d) => $.in_($.at(d, "status"), S.OPEN_DEFECT));
  const th = $.sum($.arr(tasks).map((t) => S.hours($.at(t, "est"))));
  const dh = $.sum($.arr(tasks).filter((t) => $.at(t, "status") === "done").map((t) => S.hours($.at(t, "est"))));
  const g3 = $.arr(rows).filter((r) => $.at(r, "gate") === "G3");
  const threats = S.threats(F);
  return $.dict({
    feature: os.path.basename(os.path.normpath(F)),
    requirements: $.dict({
      fr: $.sum($.arr(req).map((k) => $.startswith(k, "FR"))), nfr: $.sum($.arr(req).map((k) => $.startswith(k, "NFR"))),
      stories: $.len(st), criteria: acs, open_questions: $.len(S.open_questions(F)),
      change_requests: $.len(crs), change_rate_pct: pct($.len(crs), acs),
    }),
    traceability: $.dict({ complete_pct: pct(done, total), links: $.at(tr, "links"), must_gaps: $.len($.at(tr, "must_gaps")) }),
    tests: $.dict({
      cases: $.len(tcs), run: $.len(latest), pass_rate_pct: pct($.count(judged, "PASS"), $.len(judged)),
      must_pass_rate_pct: pct($.count(must_j, "PASS"), $.len(must_j)),
      skipped_or_blocked: $.sum(latest.filter((r) => $.in_(r, $.tuple(["SKIPPED", "BLOCKED"]))).map((r) => 1)),
      automated_pct: pct($.sum($.arr(tcs).filter((t) => $.T($.at(t, "auto")) && !$.in_($.lower($.at(t, "auto")), $.tuple(["-", "no", "manual"]))).map((t) => 1)), $.len(tcs)),
    }),
    defects: $.dict({
      total: $.len(defs), open: $.len(open_d),
      open_critical: $.sum(open_d.map((d) => $.at(d, "severity") === "Critical")),
      open_major: $.sum(open_d.map((d) => $.at(d, "severity") === "Major")),
      accepted: $.sum($.arr(defs).map((d) => $.at(d, "status") === "accepted")),
    }),
    build: $.dict({
      tasks: $.len(tasks), done: $.sum($.arr(tasks).map((t) => $.at(t, "status") === "done")),
      blocked: $.sum($.arr(tasks).map((t) => $.at(t, "status") === "blocked")), effort_done_pct: pct(dh, th),
      code_reviews_g3: $.len(g3),
    }),
    security: $.dict({ threats: $.len(threats), open: $.sum($.arr(threats).map((t) => $.lower($.get(t, "status", "")) === "open")) }),
    gates: $.dict({
      furthest: $.max(first, { default: "none" }),
      with_conditions: $.sum($.arr(rows).map((r) => $.at(r, "decision") === "approved-with-conditions")),
      built_before_freeze: S.built_before_freeze(F, gate_log),
      delegated: $.len(S.unread(rows)),
      rejected: $.sum($.arr(rows).map((r) => $.at(r, "decision") === "rejected")),
      days_g1_to_g2: span("G1", "G2"), days_g2_to_g4: span("G2", "G4"),
      days_g4_to_g5: span("G4", "G5"), days_g1_to_g5: span("G1", "G5"),
    }),
    runs: $.dict($.zip($.tuple(["rounds", "hours_waited"]), $.or(aidlc_run.stops(F), () => $.tuple([null, null])))),
  });
}

export const ROWS = [
  $.tuple(["Requirements", null]),
  $.tuple(["FR / NFR", (m) => `${$.str($.at($.at(m, "requirements"), "fr"))} / ${$.str($.at($.at(m, "requirements"), "nfr"))}`]),
  $.tuple(["Stories / criteria", (m) => `${$.str($.at($.at(m, "requirements"), "stories"))} / ${$.str($.at($.at(m, "requirements"), "criteria"))}`]),
  $.tuple(["Open questions", (m) => $.at($.at(m, "requirements"), "open_questions")]),
  $.tuple(["Change requests after freeze", (m) => $.at($.at(m, "requirements"), "change_requests")]),
  $.tuple(["Traceability", null]),
  $.tuple(["Links complete (target 100%)", (m) => p($.at($.at(m, "traceability"), "complete_pct"))]),
  $.tuple(["Must items with a gap", (m) => $.at($.at(m, "traceability"), "must_gaps")]),
  $.tuple(["Testing", null]),
  $.tuple(["Cases / run", (m) => ($.T($.at($.at(m, "tests"), "cases")) ? `${$.str($.at($.at(m, "tests"), "cases"))} / ${$.str($.at($.at(m, "tests"), "run"))}` : "")]),
  $.tuple(["Pass rate (target > 95%)", (m) => p($.at($.at(m, "tests"), "pass_rate_pct"))]),
  $.tuple(["Must pass rate", (m) => p($.at($.at(m, "tests"), "must_pass_rate_pct"))]),
  $.tuple(["Skipped or blocked", (m) => ($.T($.at($.at(m, "tests"), "run")) ? $.at($.at(m, "tests"), "skipped_or_blocked") : "")]),
  $.tuple(["Cases with automation named", (m) => p($.at($.at(m, "tests"), "automated_pct"))]),
  $.tuple(["Defects", null]),
  $.tuple(["Open / total", (m) => ($.T($.at($.at(m, "defects"), "total")) ? `${$.str($.at($.at(m, "defects"), "open"))} / ${$.str($.at($.at(m, "defects"), "total"))}` : "")]),
  $.tuple(["Open Critical / Major", (m) => ($.T($.at($.at(m, "defects"), "total")) ? `${$.str($.at($.at(m, "defects"), "open_critical"))} / ${$.str($.at($.at(m, "defects"), "open_major"))}` : "")]),
  $.tuple(["Build", null]),
  $.tuple(["Tasks done", (m) => ($.T($.at($.at(m, "build"), "tasks")) ? `${$.str($.at($.at(m, "build"), "done"))} / ${$.str($.at($.at(m, "build"), "tasks"))}` : "")]),
  $.tuple(["Effort done", (m) => p($.at($.at(m, "build"), "effort_done_pct"))]),
  $.tuple(["Code reviews recorded (G3) / tasks done", (m) => ($.T($.at($.at(m, "build"), "done")) || $.T($.at($.at(m, "build"), "code_reviews_g3")) ? `${$.str($.at($.at(m, "build"), "code_reviews_g3"))} / ${$.str($.at($.at(m, "build"), "done"))}` : "")]),
  $.tuple(["Security", null]),
  $.tuple(["Threats open / total", (m) => ($.T($.at($.at(m, "security"), "threats")) ? `${$.str($.at($.at(m, "security"), "open"))} / ${$.str($.at($.at(m, "security"), "threats"))}` : "")]),
  $.tuple(["Gates", null]),
  $.tuple(["Furthest gate approved", (m) => $.at($.at(m, "gates"), "furthest")]),
  $.tuple(["Approved with conditions / rejected", (m) => `${$.str($.at($.at(m, "gates"), "with_conditions"))} / ${$.str($.at($.at(m, "gates"), "rejected"))}`]),
  $.tuple(["Built before Spec Freeze (R1)", (m) => $.or($.at($.at(m, "gates"), "built_before_freeze"), () => ($.T($.at($.at(m, "build"), "done")) ? "no" : ""))]),
  $.tuple(["Approved by delegation, read by nobody", (m) => $.at($.at(m, "gates"), "delegated")]),
  $.tuple(["Days G1 → G2 (spec)", (m) => d($.at($.at(m, "gates"), "days_g1_to_g2"))]),
  $.tuple(["Days G2 → G4 (build and test)", (m) => d($.at($.at(m, "gates"), "days_g2_to_g4"))]),
  $.tuple(["Days G1 → G5 (intent to deploy approval)", (m) => d($.at($.at(m, "gates"), "days_g1_to_g5"))]),
  $.tuple(["Rounds asked in runs / hours waited for a person", (m) => ($.T($.at($.at(m, "runs"), "rounds")) ? `${$.str($.at($.at(m, "runs"), "rounds"))} / ${$.str($.at($.at(m, "runs"), "hours_waited"))}` : "")]),
];
export const p = (v) => (v == null ? "" : `${$.str(v)}%`);
export const d = (v) => (v == null ? "" : $.str(v));
export function main() {
  const ap = argparse.ArgumentParser({ description: __doc__, formatter_class: argparse.RawDescriptionHelpFormatter });
  ap.add_argument("--root", { help: "one feature: folder, number (003) or name. Default: every feature" });
  ap.add_argument("--format", { default: "md", choices: ["md", "json"] });
  const a = ap.parse_args();
  const cfg = aidlc_config.load();
  const root = aidlc_config.specs_root(cfg);
  const feats = ($.T(a.root) ? [S.resolve_feature(a.root, root)] : S.feature_folders(root));
  if (!$.T(feats) || !$.T($.at(feats, 0))) {
    sys.exit(`no feature folder found (${$.str($.or(a.root, () => root))})`);
  }
  const data = $.arr(feats).map((F) => measure(F, $.at($.at(cfg, "specs"), "gate_log")));
  if ($.method(a, "format") === "json") {
    $.print(json.dumps($.dict({ date: datetime.date.today().isoformat(), features: data }), { indent: 2 }));
    return;
  }
  $.print(`# AI-DLC lifecycle metrics (${$.str(datetime.date.today().isoformat())})\n`);
  $.print((("| Metric | " + $.join(" | ", data.map((m) => $.at(m, "feature")))) + " |"));
  $.print(("|---|" + $.times("---|", $.len(data))));
  for (const [name, fn] of $.iter(ROWS)) {
    if (fn == null) {
      $.print((`| **${$.str(name)}** |` + $.times(" |", $.len(data))));
    } else {
      $.print(((`| ${$.str(name)} | ` + $.join(" | ", data.map((m) => $.str(fn(m))))) + " |"));
    }
  }
  $.print("\nCounted from the spec folders; an empty cell means that artifact does not exist yet. Deployment frequency, lead time, change failure rate and time to restore come from the project's DORA tooling.");
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
