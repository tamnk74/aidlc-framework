#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-release-readiness/scripts/release_gate.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as S from "../../aidlc-workflow-status/scripts/aidlc_specs.mjs";
import * as aidlc_config from "../../aidlc-workflow-status/scripts/aidlc_config.mjs";
const { argparse, csv, glob, os, re, sys } = $.std;
/*Evaluate AI-DLC release readiness (QA exit criteria) from the artifacts.

Usage:
  release_gate.mjs --root NNN [--min-pass-must 100] [--min-pass-all 95]
      [--max-open-critical 0] [--max-open-major 0] [--allow-open-tasks]

Reads qa/test-cases.md, qa/results.csv (latest row per TC wins), qa/defects/DEF-*.md,
inception/user-stories.md, construction/tasks.md, qa/design-review.md (if present).
Prints the evidence and a PROPOSED recommendation: GO, GO with accepted risks, or NO-GO.
The recommendation in release-readiness.md and the G4 approval are human decisions.
Exit 1 when the proposal is NO-GO. */

// project config (aidlc/config.toml) and the shared readers
export const OPEN = $.tuple(["open", "in-progress", "fixed", "reopened"]);
export function main() {
  let r, must, pm, pa, accepted, not_run, k, v, t, sev, st, openx, mism;
  const ap = argparse.ArgumentParser();
  ap.add_argument("--root", { required: true, help: "feature number or folder" });
  const QA = $.at(aidlc_config.load(), "qa");  // defaults from aidlc/config.toml [qa]
  ap.add_argument("--min-pass-must", { type: $.float, default: $.at(QA, "min_pass_must") });
  ap.add_argument("--min-pass-all", { type: $.float, default: $.at(QA, "min_pass_all") });
  ap.add_argument("--max-open-critical", { type: $.int, default: $.at(QA, "max_open_critical") });
  ap.add_argument("--max-open-major", { type: $.int, default: $.at(QA, "max_open_major") });
  ap.add_argument("--allow-open-tasks", { action: "store_true" });
  const a = ap.parse_args();
  const F = S.resolve_feature(a.root, aidlc_config.specs_root());
  if (!$.T(F)) {
    sys.exit(`no feature matches ${$.repr(a.root)}`);  // an unknown folder would read as an empty feature
  }
  const J = (...p) => os.path.join(F, ...$.arr(p));
  const res = [];  // (level, check, detail)  level: PASS, RISK (acceptable with sign-off), FAIL
  const cases = $.dict($.arr(S.test_cases(F)).map((t) => [$.at(t, "id"), t]));
  const latest = $.dict();
  if (os.path.exists(J("qa", "results.csv"))) {
    for (r of $.iter(csv.DictReader($.open(J("qa", "results.csv"), { encoding: "utf-8" })))) {
      $.put(latest, $.at(r, "tc"), r);
    }
  }
  const ok = (i) => $.in_($.get($.get(latest, i, $.dict()), "result"), $.tuple(["PASS", "ACCEPTED"]));
  if (!$.T(cases)) {
    $.append(res, $.tuple(["FAIL", "Test cases", "qa/test-cases.md has no TC rows"]));
  } else {
    must = $.arr($.items(cases)).filter(([k, v]) => $.startswith($.lower($.get(v, "priority", "")), "must")).map(([k, v]) => k);
    pm = (must.length > 0 ? $.over($.times(100, $.sum($.map(ok, must))), $.len(must)) : 100);
    pa = $.over($.times(100, $.sum($.map(ok, cases))), $.len(cases));
    $.append(res, $.tuple([
      ($.ge(pm, a.min_pass_must) ? "PASS" : "FAIL"), `Must cases pass >= ${$.fmt(a.min_pass_must, "g")}%`,
      `${$.str($.sum($.map(ok, must)))}/${$.str($.len(must))} (${$.fmt(pm, ".0f")}%)`,
    ]));
    $.append(res, $.tuple([
      ($.ge(pa, a.min_pass_all) ? "PASS" : "RISK"), `All cases pass >= ${$.fmt(a.min_pass_all, "g")}%`,
      `${$.str($.sum($.map(ok, cases)))}/${$.str($.len(cases))} (${$.fmt(pa, ".0f")}%)`,
    ]));
    accepted = $.arr(cases).filter((k) => $.get($.get(latest, k, $.dict()), "result") === "ACCEPTED");
    if (accepted.length > 0) {
      $.append(res, $.tuple(["RISK", "Cases accepted without passing", $.join(", ", accepted)]));
    }
    not_run = must.filter((k) => !$.in_(k, latest));
    if (not_run.length > 0) {
      $.append(res, $.tuple(["FAIL", "Must cases not run", $.join(", ", $.slice(not_run, null, 20))]));
    }
  }
  const must_acs = $.arr($.values(S.stories(F))).filter((s) => $.T(S.is_must(s))).flatMap((s) => $.list($.at(s, "acs")));
  let proven = $.set();
  for ([k, v] of $.iter($.items(cases))) {
    if ($.T(ok(k))) {
      proven = $.ior(proven, $.set($.at(v, "covers")));
    }
  }
  const gap = must_acs.filter((ac) => !$.in_(ac, proven));
  if (must_acs.length > 0) {
    $.append(res, $.tuple([
      (!(gap.length > 0) ? "PASS" : "FAIL"), "Every Must AC proven by a passing case",
      (`${$.str(($.len(must_acs) - $.len(gap)))}/${$.str($.len(must_acs))}` + (gap.length > 0 ? `; missing ${$.join(", ", $.slice(gap, null, 15))}` : "")),
    ]));
  } else if (!os.path.isfile(J("change.md"))) {
    // a fast-lane page keeps its criteria on the page
    $.append(res, $.tuple(["FAIL", "Every Must AC proven by a passing case", "no Must criterion can be read in inception/user-stories.md"]));
  }
  const op = $.dict({ critical: [], major: [], minor: [], trivial: [] });
  for (const f of $.iter(glob.glob(J("qa", "defects", "DEF-*.md")))) {
    t = $.open(f, { encoding: "utf-8" }).read();
    sev = $.lower($.at($.or(re.search(String.raw`(?mi)^Severity:\s*(\w+)`, t), () => [null, ""]), 1));
    st = $.lower($.at($.or(re.search(String.raw`(?mi)^Status:\s*(\S+)`, t), () => [null, ""]), 1));
    if ($.in_(st, OPEN) && $.in_(sev, op)) {
      $.append($.at(op, sev), $.slice(os.path.basename(f), null, 8));
    }
  }
  $.append(res, $.tuple([
    ($.le($.len($.at(op, "critical")), a.max_open_critical) ? "PASS" : "FAIL"), `Open Critical <= ${$.str(a.max_open_critical)}`,
    ($.join(", ", $.at(op, "critical")) || "none"),
  ]));
  $.append(res, $.tuple([
    ($.le($.len($.at(op, "major")), a.max_open_major) ? "PASS" : "FAIL"), `Open Major <= ${$.str(a.max_open_major)}`,
    ($.join(", ", $.at(op, "major")) || "none"),
  ]));
  if ($.T($.at(op, "minor")) || $.T($.at(op, "trivial"))) {
    $.append(res, $.tuple(["RISK", "Open Minor/Trivial (known issues)", $.join(", ", $.plus($.at(op, "minor"), $.at(op, "trivial")))]));
  }
  const tasks = S.table_rows(S.read(J("construction", "tasks.md")), String.raw`^T-\w+`);
  if ($.T(tasks)) {
    openx = $.arr(tasks).filter((t) => $.replace($.lower($.get(t, "status", "todo")), " ", "-") !== "done").map((t) => $.at(t, "id"));
    $.append(res, $.tuple([
      (!(openx.length > 0) ? "PASS" : ($.T(a.allow_open_tasks) ? "RISK" : "FAIL")), "All tasks done",
      (openx.length > 0 ? (`${$.str($.len(openx))} open: ${$.join(", ", $.slice(openx, null, 10))}` + ($.T(a.allow_open_tasks) ? " (let through by --allow-open-tasks)" : "")) : `${$.str($.len(tasks))} tasks`),
    ]));
  }
  const dr = J("qa", "design-review.md");
  if (os.path.exists(dr)) {
    t = $.open(dr, { encoding: "utf-8" }).read();
    mism = $.len(re.findall(String.raw`\|\s*MISMATCH\s*\|`, t));
    $.append(res, $.tuple([(!mism ? "PASS" : "RISK"), "Design review of the build", (mism ? `${$.str(mism)} mismatches` : "all MATCH")]));
  }
  for (const up of $.iter($.tuple([J("inception", "user-stories.md"), J("qa", "test-cases.md")]))) {
    if (os.path.exists(up) && os.path.exists(J("qa", "results.csv")) && $.gt(os.path.getmtime(up), $.plus(os.path.getmtime(J("qa", "results.csv")), 1))) {
      $.append(res, $.tuple(["RISK", "Freshness", `${os.path.basename(up)} changed after the last recorded result; re-run affected cases`]));
    }
  }
  $.print(`# Release readiness evidence

| Check | Result | Detail |
|---|---|---|`);
  for (const [l, n, d] of $.iter(res)) {
    $.print(`| ${$.str(n)} | ${$.str(l)} | ${$.str(d)} |`);
  }
  const fails = res.filter((r) => $.at(r, 0) === "FAIL");
  const risks = res.filter((r) => $.at(r, 0) === "RISK");
  const prop = (fails.length > 0 ? "NO-GO" : (risks.length > 0 ? "GO with accepted risks" : "GO"));
  $.print(`\nProposed recommendation: ${prop}`);
  $.print("(QA writes the recommendation in release-readiness.md; PO and QA lead approve G4. Risks need a named owner.)");
  sys.exit((fails.length > 0 ? 1 : 0));
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
