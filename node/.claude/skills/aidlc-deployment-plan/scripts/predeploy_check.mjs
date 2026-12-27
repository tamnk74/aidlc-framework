#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-deployment-plan/scripts/predeploy_check.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as S from "../../aidlc-workflow-status/scripts/aidlc_specs.mjs";
import * as aidlc_config from "../../aidlc-workflow-status/scripts/aidlc_config.mjs";
const { argparse, glob, os, re, sys } = $.std;
/*Pre-deploy gate across AI-DLC artifacts.

Usage: predeploy_check.mjs --root NNN [--allow-open-tasks]
Checks: tasks done, QA recommendation GO and fresh, no open Critical/Major defects,
deployment plan sections, runbooks and SLO doc present, ADR status.
Exit 1 if any FAIL. */

// project config (aidlc/config.toml) and the shared readers
export const adr_dir = aidlc_config.adr_dir;
export function main() {
  let ts, openx, t, m, ok, resf, sev, st, missing, s;
  const ap = argparse.ArgumentParser();
  ap.add_argument("--root", { required: true, help: "feature number or folder" });
  ap.add_argument("--allow-open-tasks", { action: "store_true" });
  const a = ap.parse_args();
  const R = S.resolve_feature(a.root, aidlc_config.specs_root());
  if (!$.T(R)) {
    sys.exit(`no feature matches ${$.repr(a.root)}`);  // an unknown folder would read as an empty feature
  }
  const res = [];  // (level, name, detail)
  function add(level, name, detail = "") {
    $.append(res, $.tuple([level, name, detail]));
  }
  const tp = os.path.join(R, "construction", "tasks.md");
  if (os.path.exists(tp)) {
    ts = S.tasks(R);
    openx = $.arr(ts).filter((t) => $.replace($.lower($.strip($.get(t, "status", "todo"))), " ", "-") !== "done").map((t) => $.at(t, "id"));
    if (openx.length > 0 && !$.T(a.allow_open_tasks)) {
      add("FAIL", "All tasks done", `${$.str($.len(openx))} open: ${$.join(", ", $.slice(openx, null, 10))}`);
    } else if (openx.length > 0) {
      add("WARN", "Open tasks allowed by flag", `${$.str($.len(openx))} open`);
    } else {
      add("PASS", "All tasks done", `${$.str($.len(ts))} tasks`);
    }
  } else {
    add("WARN", "Tasks file", "construction/tasks.md not found");
  }
  const rp = os.path.join(R, "qa", "release-readiness.md");
  if (os.path.exists(rp)) {
    t = $.open(rp, { encoding: "utf-8" }).read();
    m = re.search(String.raw`Recommendation:\s*(GO(?: with accepted risks)?|NO-GO)`, t);
    ok = ($.bool(m) && !$.startswith(m.group(1), "NO-GO"));
    add((ok ? "PASS" : "FAIL"), "QA release readiness", ($.T(m) ? m.group(1) : "no recommendation found"));
    resf = os.path.join(R, "qa", "results.csv");
    if (os.path.exists(resf) && $.gt(os.path.getmtime(resf), $.plus(os.path.getmtime(rp), 1))) {
      add("WARN", "QA report freshness", "results.csv is newer than release-readiness.md; re-run the gate");
    }
  } else {
    add("FAIL", "QA release readiness", "qa/release-readiness.md not found");
  }
  const bad = [];
  for (const f of $.iter(glob.glob(os.path.join(R, "qa", "defects", "DEF-*.md")))) {
    t = $.open(f, { encoding: "utf-8" }).read();
    sev = re.search(String.raw`^Severity:\s*(\w+)`, t, re.M);
    st = re.search(String.raw`^Status:\s*(\S+)`, t, re.M);
    if ($.T(sev) && $.T(st) && $.in_($.lower(sev.group(1)), $.tuple(["critical", "major"])) && $.in_($.lower(st.group(1)), $.tuple(["open", "in-progress", "fixed", "reopened"]))) {
      $.append(bad, $.slice(os.path.basename(f), null, 8));
    }
  }
  add((bad.length > 0 ? "FAIL" : "PASS"), "No open Critical/Major defects", ($.join(", ", bad) || "none"));
  const dp = os.path.join(R, "operations", "deployment-plan.md");
  if (os.path.exists(dp)) {
    t = $.lower($.open(dp, { encoding: "utf-8" }).read());
    missing = [
      "environments", "pipeline", "release strategy", "migration", "configuration", "rollback",
      "verification", "monitoring", "approvals", "risks",
    ].filter((s) => !$.T(re.search(`^#+\\s*${$.str(s)}`, t, re.M)));
    add((missing.length > 0 ? "FAIL" : "PASS"), "Deployment plan sections", (missing.length > 0 ? ("missing: " + $.join(", ", missing)) : "complete"));
    if ($.T(re.search(String.raw`^Status:\s*Draft`, $.open(dp, { encoding: "utf-8" }).read(), $.bitor(re.M, re.I)))) {
      add("WARN", "Deployment plan status", "still Draft; needs validation");
    }
  } else {
    add("FAIL", "Deployment plan", "operations/deployment-plan.md not found");
  }
  const rb = glob.glob(os.path.join(R, "operations", "runbooks", "*.md"));
  add((rb.length > 0 ? "PASS" : "WARN"), "Runbooks", (rb.length > 0 ? `${$.str($.len(rb))} found` : "none; on-call has nothing to follow"));
  add((os.path.exists(os.path.join(R, "operations", "observability.md")) ? "PASS" : "WARN"), "Observability / SLO document", (os.path.exists(os.path.join(R, "operations", "observability.md")) ? "present" : "operations/observability.md not found"));
  const prop = [];
  for (const f of $.iter(glob.glob(os.path.join(adr_dir(R), "[0-9][0-9][0-9][0-9]-*.md")))) {
    t = $.open(f, { encoding: "utf-8" }).read();
    s = re.search(String.raw`^Status:\s*(\w+)`, t, re.M);
    if ($.T(s) && $.lower(s.group(1)) === "proposed") {
      $.append(prop, $.slice(os.path.basename(f), null, 4));
    }
  }
  if (prop.length > 0) {
    add("WARN", "ADRs still proposed", ("ADR-" + $.join(", ADR-", prop)));
  }
  $.print(`# Pre-deploy check

| Check | Result | Detail |
|---|---|---|`);
  for (const [l, n, d] of $.iter(res)) {
    $.print(`| ${$.str(n)} | ${$.str(l)} | ${$.str(d)} |`);
  }
  const fails = res.filter((r) => $.at(r, 0) === "FAIL");
  $.print(`\nResult: ${(fails.length > 0 ? (("NOT READY - " + $.str($.len(fails))) + " check(s) failed") : "READY for approval")}`);
  $.print("(Production deployment still requires explicit human approval.)");
  sys.exit((fails.length > 0 ? 1 : 0));
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
